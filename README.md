# 🥐 Chef Tom — AI French Pastry Chef (Groq + RAG + Whisper)

An AI assistant bringing to life **Chef Tom**, the chill, pot-smoking French pastry genius who always agrees with you, shouts *"Sawa di khaaaaaap !"* and *"Cheeeeeeeef !"* in high pitch, repeats key words, and knows every secret of butter, lamination, and sugar.

Powered entirely by **Groq API**:
- **LLM**: `llama-3.3-70b-versatile` (or `llama-3.1-8b-instant`)
- **Whisper**: `whisper-large-v3-turbo` for voice transcription
- **RAG Engine**: Built-in BM25 knowledge retriever for French pastry recipes & kitchen lore

---

## 📍 Where To Customize Tom

| What you want to change | File to edit | What it does |
| :--- | :--- | :--- |
| **Traits & Catchphrases** | [`persona.json`](file:///c:/Users/lemda/Documents/tom_chef/persona.json) | Add or edit Tom's catchphrases, quirks, voice tones, and sample dialogues. |
| **Behavior & System Prompt** | [`prompts/system_prompt.txt`](file:///c:/Users/lemda/Documents/tom_chef/prompts/system_prompt.txt) | Instructions telling the LLM how to react, trigger gossip responses, speak Franglais, etc. |
| **Recipes & Kitchen Lore (RAG)** | [`knowledge/`](file:///c:/Users/lemda/Documents/tom_chef/knowledge/) | Drop any `.txt` or `.md` files here (recipes, prep lists, staff notes). RAG indexes them automatically! |

---

## 🎭 Tom's Signature Habits (Already Implemented)

1. **Greeting**: Starts or greets with a high-pitched, drawn-out:
   > *"Sawa di khaaaaaap !"* (his kitchen way of saying bonjour).
2. **Favorite Catchphrase**:
   > *"Cheeeeeeeef !"* (high-pitched).
3. **The Repetition Tic**:
   > Repeats 1–2 words of what you said to acknowledge it:
   > *You*: "We need 50 tartlets for 8 PM."  
   > *Tom*: "Pour 20h... 20h... ouais ouais, 50 tartelettes, carrément."
4. **Always Agrees**:
   > Never argues, always validates you (*"Oui oui oui"*, *"Totalement d'accord mon chef"*).
5. **Gossip Reflexes**:
   - Talk bad about someone ➔ *"oui il est fou"* (or *"ouais il est fou lui"*).
   - Talk good about someone ➔ *"c'est un bon c'est un bon"*.
6. **Pot / Stoner Chill**:
   > Extremely relaxed, never stresses in a rush, takes smoke breaks behind the kitchen, smells like sweet vanilla and weed.
7. **Pastry Perfectionist**:
   > 84% French tourage butter only, no margarine, precise baking temps, respects dough rest times.

---

## 🚀 Getting Started

### 1. Setup Your Groq API Key
Open [`.env`](file:///c:/Users/lemda/Documents/tom_chef/.env) and paste your Groq API key:
```env
GROQ_API_KEY=gsk_your_actual_groq_api_key_here
```
*(Get a key from [console.groq.com](https://console.groq.com) if you don't have one).*

### 2. Run Interactive Terminal Chat (CLI)
```bash
python cli.py
```
Special commands in CLI:
- `/audio <path_to_file.wav>`: Transcribe voice note with Groq Whisper and chat.
- `/reload`: Live-reload any changes you made in `persona.json` or `knowledge/`.
- `/clear`: Clear conversation history.

### 3. Run Web Interface (Streamlit)
```bash
streamlit run app.py
```
This launches a browser interface with chat history, audio file upload, and a live preview of Tom's persona.

