import os
import time
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from chef_tom import ChefTom

app = FastAPI(title="Appel avec Chef Tom")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

os.makedirs("gifs", exist_ok=True)
app.mount("/gifs", StaticFiles(directory="gifs"), name="gifs")

# Chef Tom instance (Groq openai/gpt-oss-20b + 60% pitch male voice)
chef = ChefTom(pitch="+60Hz")


@app.get("/", response_class=HTMLResponse)
async def get_call_ui():
    index_path = os.path.join("static", "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.post("/api/call/start")
async def start_call():
    """Starts call and returns Tom's audio greeting."""
    chef.reset_history()
    greeting_text = (
        "sawa di khaaaaaaaaaaaaaaaaaaaaaaaaap ! Allô cheeeeeeeeeeeeeeeeeeeeeeeeeeeeeefff, "
        "je fume un truc là... dis-moi paaaaaaaaaaaaaaaaaaaaaaapppppppiiiiiiiiii !"
    )
    chef.history.append({"role": "assistant", "content": greeting_text})

    # Generate speech
    audio_path = "static/tom_greeting.mp3"
    await chef.speak_async(greeting_text, output_path=audio_path)

    return {
        "text": greeting_text,
        "audio_url": f"/{audio_path}?t={int(time.time())}"
    }


@app.post("/api/call/turn")
async def call_turn(audio: UploadFile = File(...)):
    """Processes user speech from microphone and returns Tom's short spoken response."""
    try:
        audio_bytes = await audio.read()
        if len(audio_bytes) < 5:
            return JSONResponse(status_code=400, content={"error": "Audio trop court"})

        # Check if text fallback was sent
        if audio_bytes.startswith(b"text:"):
            user_transcript = audio_bytes[5:].decode("utf-8")
        else:
            # Transcribe with Groq Whisper
            user_transcript = chef.transcribe(audio_bytes, filename=audio.filename or "input.webm")

        if not user_transcript.strip():
            fallback_msg = "Je fume là cheeeeeeeeeeeeeeeeeeefff..."
            reply_file = f"static/tom_reply_{int(time.time())}.mp3"
            await chef.speak_async(fallback_msg, reply_file)
            return {
                "user_text": "(bruit / silence)",
                "tom_text": fallback_msg,
                "audio_url": f"/{reply_file}"
            }

        # Generate Tom's brief response via Groq openai/gpt-oss-20b
        tom_reply = chef.chat(user_transcript)

        # Synthesize French male voice at +60Hz pitch
        reply_file = f"static/tom_reply_{int(time.time())}.mp3"
        await chef.speak_async(tom_reply, reply_file)

        return {
            "user_text": user_transcript,
            "tom_text": tom_reply,
            "audio_url": f"/{reply_file}"
        }

    except Exception as e:
        print(f"[Call Turn Error] {e}")
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.post("/api/call/end")
async def end_call():
    """Hangs up the call."""
    farewell = "Allez, je file fumer cheeeeeeeeeeeeeeeeeeefff ! À plus paaaaaaaaapppppppiiiiiiiiii !"
    farewell_file = "static/tom_farewell.mp3"
    await chef.speak_async(farewell, farewell_file)
    chef.reset_history()
    return {
        "text": farewell,
        "audio_url": f"/{farewell_file}?t={int(time.time())}"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
