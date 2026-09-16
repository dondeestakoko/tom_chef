import os
import time
import base64
from fastapi import FastAPI, Request, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Scope, Receive, Send
from chef_tom import ChefTom

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(title="Appel avec Chef Tom")

class VercelPathMiddleware:
    """Ensures requests rewritten by Vercel to api/index.py are dispatched to the right endpoint."""
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            matched = (
                headers.get(b"x-route-path")
                or headers.get(b"x-matched-path")
                or headers.get(b"x-vercel-matched-path")
                or headers.get(b"x-forwarded-uri")
                or headers.get(b"x-original-uri")
                or headers.get(b"x-rewrite-url")
            )
            if matched:
                path_str = matched.decode("utf-8")
                if "?" in path_str:
                    path_str = path_str.split("?", 1)[0]
                scope["path"] = path_str
            else:
                raw_path = scope.get("path", "")
                query = scope.get("query_string", b"").decode("utf-8")
                if "action=turn" in query:
                    scope["path"] = "/api/call/turn"
                elif "action=start" in query:
                    scope["path"] = "/api/call/start"
                elif "action=end" in query:
                    scope["path"] = "/api/call/end"
                elif "action=health" in query:
                    scope["path"] = "/api/health"
        await self.app(scope, receive, send)

app.add_middleware(VercelPathMiddleware)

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

# Chef Tom instance (Groq openai/gpt-oss-20b + normal pitch male voice, upbeat rate)
chef = ChefTom(pitch="+0Hz", rate="+10%")

# Preload greeting MP3 as base64 so start_call returns it directly in memory
GREETING_AUDIO_B64 = ""
for g_candidate in [
    os.path.join(STATIC_DIR, "tom_greeting.mp3"),
    os.path.join(BASE_DIR, "public", "tom_greeting.mp3"),
    os.path.join(BASE_DIR, "static", "tom_greeting.mp3")
]:
    if os.path.exists(g_candidate):
        try:
            with open(g_candidate, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
                GREETING_AUDIO_B64 = f"data:audio/mp3;base64,{b64}"
                break
        except Exception:
            pass


@app.get("/", response_class=HTMLResponse)
async def get_call_ui():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        index_path = os.path.join(BASE_DIR, "static", "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@app.get("/health")
@app.get("/api/health")
@app.get("/api/index.py/health")
@app.get("/api/index.py")
@app.get("/index.py")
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
@app.get("/api/index.py/tom_greeting.mp3")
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
@app.post("/api/index.py/call/start")
@app.post("/api/index.py/start")
async def start_call():
    """Starts call and returns Tom's audio greeting."""
    chef.reset_history()
    greeting_text = (
        "Sawa di khap ! Bonjour chef ! C'est Tom, en direct du Lancaster aux Champs-Élysées ! Comment tu vas aujourd'hui ?"
    )
    chef.history.append({"role": "assistant", "content": greeting_text})

    # Return base64 directly so client doesn't need to do another HTTP fetch
    audio_data_url = GREETING_AUDIO_B64 or "/tom_greeting.mp3"
    return {
        "text": greeting_text,
        "audio_url": audio_data_url
    }


@app.post("/api/call/turn")
@app.post("/call/turn")
@app.post("/api/index.py/call/turn")
@app.post("/api/index.py/turn")
@app.post("/api/index.py")
@app.post("/index.py")
async def call_turn(request: Request):
    """Processes user speech from microphone or text turn and returns Tom's short spoken response."""
    try:
        content_type = request.headers.get("content-type", "").lower()
        audio_bytes = b""
        filename = "speech.webm"
        user_transcript = ""

        if "application/json" in content_type:
            body = await request.json()
            if body.get("text"):
                user_transcript = body["text"].strip()
            elif body.get("audio_base64"):
                raw_b64 = body["audio_base64"]
                if "," in raw_b64:
                    raw_b64 = raw_b64.split(",", 1)[1]
                audio_bytes = base64.b64decode(raw_b64)
                filename = body.get("filename", "speech.webm")
        else:
            # Fallback for multipart/form-data
            form = await request.form()
            upload = form.get("audio")
            if upload is not None:
                if hasattr(upload, "read"):
                    audio_bytes = await upload.read()
                    filename = getattr(upload, "filename", "speech.webm") or "speech.webm"
                elif isinstance(upload, str):
                    audio_bytes = upload.encode("utf-8")

        # If audio starts with text fallback
        if audio_bytes.startswith(b"text:"):
            user_transcript = audio_bytes[5:].decode("utf-8", errors="ignore").strip()

        # If we have audio and no direct text transcript yet, transcribe with Groq Whisper
        if not user_transcript and audio_bytes:
            if len(audio_bytes) < 150:
                # Too short for real speech
                user_transcript = ""
            else:
                try:
                    user_transcript = chef.transcribe(audio_bytes, filename=filename)
                except Exception as tr_err:
                    print(f"[Transcribe Error] {tr_err}")
                    err_msg = f"⚠️ Erreur Whisper: {type(tr_err).__name__} ({str(tr_err)[:80]})"
                    return {
                        "user_text": "(erreur micro)",
                        "tom_text": err_msg,
                        "text": err_msg,
                        "audio_url": ""
                    }

        if not user_transcript or not user_transcript.strip():
            fallback_msg = "Je fume là chef..."
            audio_data_url = ""
            try:
                audio_data_url = await chef.speak_to_base64_async(fallback_msg)
            except Exception:
                pass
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
        err_msg = f"⚠️ Erreur serveur: {type(e).__name__} ({str(e)[:80]})"
        return JSONResponse(
            status_code=500,
            content={
                "user_text": "...",
                "tom_text": err_msg,
                "text": err_msg,
                "audio_url": ""
            }
        )


@app.post("/api/call/end")
@app.post("/call/end")
@app.post("/api/index.py/call/end")
@app.post("/api/index.py/end")
async def end_call():
    """Hangs up the call."""
    farewell = "Allez, je retourne à mes pâtisseries chef ! Passe une magnifique journée et à très vite au Lancaster !"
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

