import os
import time
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from chef_tom import ChefTom

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(title="Appel avec Chef Tom")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Resolve directories safely (support both public/ for Vercel and static/ for local)
STATIC_DIR = os.path.join(BASE_DIR, "public") if os.path.exists(os.path.join(BASE_DIR, "public")) else os.path.join(BASE_DIR, "static")
GIFS_DIR = os.path.join(BASE_DIR, "public", "gifs") if os.path.exists(os.path.join(BASE_DIR, "public", "gifs")) else os.path.join(BASE_DIR, "gifs")

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

if os.path.exists(GIFS_DIR):
    app.mount("/gifs", StaticFiles(directory=GIFS_DIR), name="gifs")

# Chef Tom instance (Groq openai/gpt-oss-20b + 60% pitch male voice)
chef = ChefTom(pitch="+60Hz")


@app.get("/", response_class=HTMLResponse)
async def get_call_ui():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        index_path = os.path.join(BASE_DIR, "static", "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


from fastapi.responses import FileResponse

@app.get("/health")
@app.get("/api/health")
async def health_check():
    key = os.getenv("GROQ_API_KEY", "")
    return {
        "status": "ok",
        "chef": "ready",
        "groq_api_key_configured": bool(key),
        "key_preview": (key[:7] + "..." + key[-4:]) if len(key) > 12 else ("MISSING" if not key else "TOO_SHORT")
    }


@app.get("/tom_greeting.mp3")
@app.get("/api/tom_greeting.mp3")
async def get_tom_greeting_file():
    for candidate in [
        os.path.join(STATIC_DIR, "tom_greeting.mp3"),
        os.path.join(BASE_DIR, "public", "tom_greeting.mp3"),
        os.path.join(BASE_DIR, "static", "tom_greeting.mp3")
    ]:
        if os.path.exists(candidate):
            return FileResponse(candidate, media_type="audio/mpeg")
    return JSONResponse(status_code=404, content={"error": "tom_greeting.mp3 non trouvé"})


@app.post("/api/call/start")
@app.post("/call/start")
async def start_call():
    """Starts call and returns Tom's audio greeting."""
    chef.reset_history()
    greeting_text = (
        "Sawa di khap ! Allô chef, je fume un truc là... Dis-moi papi !"
    )
    chef.history.append({"role": "assistant", "content": greeting_text})

    # Use pre-rendered French male voice HenriNeural audio
    audio_data_url = "/tom_greeting.mp3"
    return {
        "text": greeting_text,
        "audio_url": audio_data_url
    }


@app.post("/api/call/turn")
@app.post("/call/turn")
async def call_turn(audio: UploadFile = File(...)):
    """Processes user speech from microphone and returns Tom's short spoken response."""
    try:
        audio_bytes = await audio.read()
        if len(audio_bytes) < 5:
            return JSONResponse(status_code=400, content={"error": "Audio trop court", "text": "...", "tom_text": "..."})

        # Check if text fallback was sent
        if audio_bytes.startswith(b"text:"):
            user_transcript = audio_bytes[5:].decode("utf-8")
        else:
            # Transcribe with Groq Whisper
            try:
                user_transcript = chef.transcribe(audio_bytes, filename=audio.filename or "input.webm")
            except Exception as tr_err:
                print(f"[Transcribe Error] {tr_err}")
                user_transcript = ""

        if not user_transcript.strip():
            fallback_msg = "Je fume là chef..."
            audio_data_url = await chef.speak_to_base64_async(fallback_msg)
            return {
                "user_text": "(bruit / silence)",
                "tom_text": fallback_msg,
                "text": fallback_msg,
                "audio_url": audio_data_url or ""
            }

        # Generate Tom's brief response via Groq openai/gpt-oss-20b
        tom_reply = chef.chat(user_transcript)

        # Synthesize French male voice at +60Hz pitch in-memory
        audio_data_url = ""
        try:
            audio_data_url = await chef.speak_to_base64_async(tom_reply)
        except Exception as tts_err:
            print(f"[TTS Error in call_turn] {tts_err}")

        return {
            "user_text": user_transcript,
            "tom_text": tom_reply,
            "text": tom_reply,
            "audio_url": audio_data_url or ""
        }

    except Exception as e:
        print(f"[Call Turn Error] {e}")
        safe_reply = "Tranquille papi, chef !"
        return {
            "user_text": "...",
            "tom_text": safe_reply,
            "text": safe_reply,
            "audio_url": ""
        }


@app.post("/api/call/end")
@app.post("/call/end")
async def end_call():
    """Hangs up the call."""
    farewell = "Allez, je file fumer chef ! À plus papi !"
    audio_data_url = ""
    try:
        audio_data_url = await chef.speak_to_base64_async(farewell)
    except Exception as tts_err:
        print(f"[TTS Error in end_call] {tts_err}")
    chef.reset_history()
    return {
        "text": farewell,
        "tom_text": farewell,
        "audio_url": audio_data_url or ""
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

