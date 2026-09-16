import json
import os
import re
import asyncio
import base64
import tempfile
import urllib.request
import urllib.parse
from typing import List, Dict, Optional, Union, BinaryIO
from dotenv import load_dotenv
from groq import Groq
import edge_tts

try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except ImportError:
    pass

from rag_engine import RAGEngine

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))



def prepare_phonetics_for_speech(text: str) -> str:
    """
    Cleans text for natural speech synthesis without repeated letters:
    - Removes markdown/HTML tags
    - Collapses any repeated letters (e.g. cheeeef -> chèfe, khaaaap -> khap)
    - Pronounces 'chef' cleanly as 'Chèfe' (soft French ending)
    - Pronounces Thai greeting as 'Sawadi kap'
    - Preserves natural laughter like 'Ahaha !' or 'Hahaha !'
    """
    clean = re.sub(r"<[^>]+>", "", text)
    clean = clean.replace("*", "").replace("#", "").replace("_", "").replace("`", "")

    # Collapse repeated letters (e.g. eeeee -> e, aaaaa -> a)
    clean = re.sub(r"([a-zA-Zàâäéèêëîïôöùûüç])\1{2,}", r"\1", clean)

    # Clean Thai greeting
    clean = re.sub(r"\bsawa\s*di\s*kh[a-z]+\b", "Sawadi kap", clean, flags=re.IGNORECASE)

    # Clean chef (Chèfe gives soft natural ending without repeated letters)
    clean = re.sub(r"\bch[eéè]+f+\b", "Chèfe", clean, flags=re.IGNORECASE)

    # Clean papi
    clean = re.sub(r"\bp[aáà]+p+i+\b", "Papi", clean, flags=re.IGNORECASE)

    clean = re.sub(r"\s+", " ", clean).strip()
    return clean



class ChefTom:
    """
    AI Chef Tom - The French Pastry Chef at Hôtel Lancaster Paris (5 étoiles).
    - LLM: Groq `openai/gpt-oss-20b` for natural, joyful, and engaging conversation
    - Whisper: Groq `whisper-large-v3-turbo`
    - Voice: High-fidelity natural French Male Voice at normal pitch (edge-tts `fr-FR-HenriNeural`)
    - Demeanor: Joyful, always happy, speaks in an upbeat cadence, hates conflicts, loves women, works at Hôtel Lancaster
    - RAG: Pastry knowledge retriever
    """

    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        model: str = "openai/gpt-oss-20b",
        whisper_model: str = "whisper-large-v3-turbo",
        tts_voice: str = "fr-FR-HenriNeural",
        pitch: str = "+0Hz",   # Normal masculine pitch (not high!)
        rate: str = "+10%",    # Lively, slightly quicker cadence because he is always happy
        persona_path: str = "persona.json",
        prompt_path: str = "prompts/system_prompt.txt",
        knowledge_dir: str = "knowledge",
    ):
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.whisper_model = whisper_model
        self.tts_voice = tts_voice
        self.pitch = pitch
        self.rate = rate

        self.persona_path = persona_path if os.path.isabs(persona_path) else os.path.join(BASE_DIR, persona_path)
        self.prompt_path = prompt_path if os.path.isabs(prompt_path) else os.path.join(BASE_DIR, prompt_path)
        resolved_knowledge = knowledge_dir if os.path.isabs(knowledge_dir) else os.path.join(BASE_DIR, knowledge_dir)

        # Initialize Groq client
        self.client = Groq(api_key=self.groq_api_key) if self.groq_api_key else None

        # Initialize RAG
        self.rag = RAGEngine(knowledge_dir=resolved_knowledge)

        # Load Persona and Prompt Template
        self.persona = self._load_persona()
        self.prompt_template = self._load_prompt_template()

        # Multi-turn memory
        self.history: List[Dict[str, str]] = []

    def _load_persona(self) -> Dict:
        for candidate in [self.persona_path, os.path.join(BASE_DIR, "persona.json"), os.path.join(BASE_DIR, "api", "persona.json"), "/var/task/persona.json", "/var/task/api/persona.json", "persona.json"]:
            if candidate and os.path.exists(candidate):
                try:
                    with open(candidate, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
        return {}

    def _load_prompt_template(self) -> str:
        for candidate in [self.prompt_path, os.path.join(BASE_DIR, "prompts", "system_prompt.txt"), os.path.join(BASE_DIR, "api", "prompts", "system_prompt.txt"), "/var/task/prompts/system_prompt.txt", "/var/task/api/prompts/system_prompt.txt", "prompts/system_prompt.txt"]:
            if candidate and os.path.exists(candidate):
                try:
                    with open(candidate, "r", encoding="utf-8") as f:
                        return f.read()
                except Exception:
                    pass
        return "Tu es Chef Tom, le chef pâtissier de l'Hôtel Lancaster aux Champs-Élysées. Tu es toujours joyeux, positif, tu détestes les conflits et tu as une conversation naturelle et chaleureuse."

    def build_system_message(self, user_query: str) -> str:
        rag_context = self.rag.query(user_query, top_k=2)
        return self.prompt_template.format(rag_context=rag_context)

    def get_client(self) -> Optional[Groq]:
        if not self.client:
            key = self.groq_api_key or os.getenv("GROQ_API_KEY")
            if key:
                self.groq_api_key = key
                self.client = Groq(api_key=key)
        return self.client

    def chat(self, user_message: str) -> str:
        """Sends user message to Groq (openai/gpt-oss-20b) and gets a natural conversational response."""
        client = self.get_client()
        if not client:
            return "⚠️ Clé GROQ_API_KEY manquante sur Vercel chef."

        system_instruction = self.build_system_message(user_message)
        messages = [{"role": "system", "content": system_instruction}]

        for turn in self.history:
            messages.append(turn)

        messages.append({"role": "user", "content": user_message})

        try:
            # Call Groq with reasoning_format hidden so tokens are not stolen by reasoning
            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.6,
                "max_tokens": 500,
            }
            try:
                response = self.client.chat.completions.create(
                    reasoning_format="hidden",
                    **kwargs
                )
            except Exception:
                response = self.client.chat.completions.create(**kwargs)

            raw_reply = response.choices[0].message.content or ""
            # Join lines into natural fluid conversational speech
            reply = " ".join([l.strip() for l in raw_reply.split("\n") if l.strip()])
            if not reply:
                reply = "Avec grand plaisir chef, tout va pour le mieux au Lancaster !"

            # Update history
            self.history.append({"role": "user", "content": user_message})
            self.history.append({"role": "assistant", "content": reply})
            if len(self.history) > 12:
                self.history = self.history[-12:]

            return reply

        except Exception as e:
            print(f"[Groq Chat Error] {e}")
            return f"⚠️ Erreur Groq: {type(e).__name__} ({str(e)[:80]})"

    def transcribe(self, audio_data: Union[str, BinaryIO, bytes], filename: str = "audio.webm") -> str:
        """Transcribes incoming microphone audio using Groq Whisper."""
        client = self.get_client()
        if not client:
            print("[Whisper Error] GROQ_API_KEY is not set.")
            return ""

        if isinstance(audio_data, str):
            with open(audio_data, "rb") as f:
                file_bytes = f.read()
            audio_tuple = (os.path.basename(audio_data), file_bytes)
        elif isinstance(audio_data, bytes):
            audio_tuple = (filename, audio_data)
        else:
            file_bytes = audio_data.read()
            fname = getattr(audio_data, "name", filename)
            audio_tuple = (fname, file_bytes)

        transcription = client.audio.transcriptions.create(
            file=audio_tuple,
            model=self.whisper_model,
            prompt="Chef Tom, restaurant, pâtisserie, bonjour, sawa di khap, blague, humour, rire, femmes, meufs, croissants, chef, papi",
            language="fr",
            temperature=0.0
        )
        return transcription.text.strip()

    async def speak_to_base64_async(self, text: str) -> str:
        """Generates realistic French male voice in memory and returns a base64 data URI."""
        try:
            clean_speech = prepare_phonetics_for_speech(text)
            communicate = edge_tts.Communicate(
                clean_speech,
                self.tts_voice,
                pitch=self.pitch,
                rate=self.rate
            )
            audio_bytes = bytearray()
            try:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_bytes.extend(chunk["data"])
            except Exception as stream_err:
                print(f"[TTS Stream Warning] {stream_err}")

            # Fallback to temp file if stream is empty
            if not audio_bytes:
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                    tmp_path = tmp.name
                try:
                    await communicate.save(tmp_path)
                    with open(tmp_path, "rb") as f:
                        audio_bytes = bytearray(f.read())
                finally:
                    if os.path.exists(tmp_path):
                        try:
                            os.remove(tmp_path)
                        except OSError:
                            pass

            # Fallback to Google French TTS if Edge TTS returned no audio
            if not audio_bytes:
                try:
                    tts_clean = clean_speech
                    tts_clean = re.sub(r'([a-zA-Zàâäéèêëîïôöùûüç])\1{2,}', r'\1\1', tts_clean)
                    tts_clean = tts_clean.replace("Sa-waa-dii-kaaap !", "Sawadi kap").replace("Chèèèèèfe !", "Chèfe !").replace("Paaaapiiii !", "Papi !")
                    url = "https://translate.google.com/translate_tts?ie=UTF-8&tl=fr&client=tw-ob&q=" + urllib.parse.quote(tts_clean[:250])
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                    with urllib.request.urlopen(req, timeout=6) as resp:
                        audio_bytes = bytearray(resp.read())
                except Exception as g_err:
                    print(f"[Google TTS Fallback Warning] {g_err}")

            if audio_bytes:
                b64 = base64.b64encode(bytes(audio_bytes)).decode("utf-8")
                return f"data:audio/mp3;base64,{b64}"
        except Exception as e:
            print(f"[TTS Error] {e}")

        return ""

    async def speak_async(self, text: str, output_path: str):
        """Generates realistic French male voice with clean phonetic elongation at +60Hz pitch."""
        clean_speech = prepare_phonetics_for_speech(text)
        communicate = edge_tts.Communicate(
            clean_speech,
            self.tts_voice,
            pitch=self.pitch,
            rate=self.rate
        )
        await communicate.save(output_path)

    def speak(self, text: str, output_path: str = "static/tom_voice.mp3") -> Optional[str]:
        """Synchronous wrapper for generating speech MP3."""
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            asyncio.run(self.speak_async(text, output_path))
            return output_path
        except Exception as e:
            print(f"[TTS Error] {e}")
            return None

    def reset_history(self):
        self.history = []
