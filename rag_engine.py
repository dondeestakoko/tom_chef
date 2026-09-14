import os
import glob
import math
import re
import unicodedata
from typing import List, Dict, Any


def strip_accents(s: str) -> str:
    """Normalize and strip accents for robust French/multilingual search."""
    return "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class RAGEngine:
    """
    Expert RAG Engine optimized for bilingual French/English culinary knowledge.
    Uses BM25 ranking with accent-insensitive tokenization and paragraph chunking.
    """

    def __init__(self, knowledge_dir: str = "knowledge", chunk_size: int = 450):
        if not os.path.isabs(knowledge_dir):
            self.knowledge_dir = os.path.join(BASE_DIR, knowledge_dir)
        else:
            self.knowledge_dir = knowledge_dir
        self.chunk_size = chunk_size
        self.chunks: List[Dict[str, Any]] = []
        self.doc_lengths: List[int] = []
        self.avg_doc_len: float = 1.0
        self.doc_freqs: Dict[str, int] = {}
        self.term_freqs: List[Dict[str, int]] = []
        self.reload()

    def _tokenize(self, text: str) -> List[str]:
        """Normalize accents and tokenize words."""
        cleaned = strip_accents(text.lower())
        return [w for w in re.findall(r"\b\w{2,}\b", cleaned, re.UNICODE)]

    def _chunk_text(self, text: str, source_name: str) -> List[Dict[str, Any]]:
        """Splits text by markdown sections and paragraphs with overlap."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        chunks = []
        current = []
        cur_len = 0

        for p in paragraphs:
            p_len = len(p)
            if cur_len + p_len > self.chunk_size and current:
                chunks.append({
                    "source": source_name,
                    "content": "\n\n".join(current)
                })
                current = [current[-1]] if len(current) > 1 else []
                cur_len = len(current[0]) if current else 0

            current.append(p)
            cur_len += p_len

        if current:
            chunks.append({
                "source": source_name,
                "content": "\n\n".join(current)
            })

        return chunks

    def reload(self):
        """Scans knowledge directory and builds BM25 index."""
        self.chunks = []
        self.term_freqs = []
        self.doc_lengths = []
        self.doc_freqs = {}

        # Check potential paths for knowledge files
        actual_dir = None
        for candidate in [self.knowledge_dir, os.path.join(BASE_DIR, "knowledge"), os.path.join(BASE_DIR, "api", "knowledge"), "/var/task/knowledge", "/var/task/api/knowledge", "knowledge"]:
            if candidate and os.path.exists(candidate) and os.path.isdir(candidate):
                actual_dir = candidate
                break

        if not actual_dir:
            return

        supported_exts = ("*.txt", "*.md")
        files = []
        for ext in supported_exts:
            files.extend(glob.glob(os.path.join(actual_dir, ext)))

        for file_path in files:
            filename = os.path.basename(file_path)
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    text = f.read()
                file_chunks = self._chunk_text(text, filename)
                self.chunks.extend(file_chunks)
            except Exception as e:
                print(f"[RAG] Warning reading {filename}: {e}")

        N = len(self.chunks)
        if N == 0:
            return

        total_words = 0
        for chunk in self.chunks:
            tokens = self._tokenize(chunk["content"])
            doc_len = len(tokens)
            self.doc_lengths.append(doc_len)
            total_words += doc_len

            tf: Dict[str, int] = {}
            for t in tokens:
                tf[t] = tf.get(t, 0) + 1
            self.term_freqs.append(tf)

            for t in tf.keys():
                self.doc_freqs[t] = self.doc_freqs.get(t, 0) + 1

        self.avg_doc_len = total_words / N if N > 0 else 1.0

    def query(self, user_query: str, top_k: int = 2) -> str:
        """Retrieves top matching recipe / lore chunks for prompt context."""
        N = len(self.chunks)
        if N == 0:
            return "Aucune recette spécifique indexée pour l'instant."

        query_tokens = self._tokenize(user_query)
        if not query_tokens:
            return "Aucune recette spécifique indexée pour l'instant."

        k1 = 1.5
        b = 0.75
        scores = [0.0] * N

        for token in query_tokens:
            if token not in self.doc_freqs:
                continue
            df = self.doc_freqs[token]
            idf = math.log(1 + (N - df + 0.5) / (df + 0.5))

            for doc_idx in range(N):
                tf = self.term_freqs[doc_idx].get(token, 0)
                if tf > 0:
                    doc_len = self.doc_lengths[doc_idx]
                    denom = tf + k1 * (1 - b + b * (doc_len / self.avg_doc_len))
                    scores[doc_idx] += idf * (tf * (k1 + 1)) / denom

        scored_indices = sorted(range(N), key=lambda i: scores[i], reverse=True)

        results = []
        for idx in scored_indices[:top_k]:
            if scores[idx] > 0.05:
                source = self.chunks[idx]["source"]
                content = self.chunks[idx]["content"]
                results.append(f"[{source}]\n{content}")

        if not results:
            return "Aucun document spécifique trouvé sur ce point."

        return "\n\n---\n\n".join(results)
