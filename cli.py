import sys
import os
from chef_tom import ChefTom

# Ensure proper UTF-8 output in Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    except Exception:
        pass


def print_banner():
    banner = """
========================================================================
   🥐  CHEF TOM - AI FRENCH PASTRY CHEF (Groq + RAG + Whisper)  🥐
========================================================================
  Commands:
    - Just type anything to chat with Tom!
    - /audio <path_to_audio_file>  : Transcribe voice with Whisper & chat
    - /reload                     : Reload persona.json & knowledge/ files
    - /clear                      : Reset conversation memory
    - exit / quit                 : Leave the pastry kitchen
========================================================================
"""
    print(banner)


def main():
    print_banner()

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("⚠️  Warning: GROQ_API_KEY not found in environment or .env file.")
        user_key = input("👉 Please enter your Groq API Key (or press Enter to exit): ").strip()
        if not user_key:
            print("Exiting. Add your key to .env file (GROQ_API_KEY=your_key) and try again.")
            return
        os.environ["GROQ_API_KEY"] = user_key

    chef = ChefTom()
    print("👨‍🍳 Chef Tom is in the pastry kitchen, apron on, flour everywhere...\n")

    # Initial greeting
    initial_greeting = chef.chat("Bonjour Chef Tom !")
    print(f"Tom: {initial_greeting}\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "q"):
                print("\nTom: Allez, je file fumer ma pause clope derrière... À plus Cheeeeeeeef ! 🥐💨")
                break

            if user_input.lower() == "/clear":
                chef.reset_history()
                print("🧹 [Memory cleared. New kitchen session started.]\n")
                continue

            if user_input.lower() == "/reload":
                chef.rag.reload()
                chef.persona = chef._load_persona()
                chef.prompt_template = chef._load_prompt_template()
                print("🔄 [Reloaded persona.json, prompts, and knowledge base!]\n")
                continue

            if user_input.startswith("/audio "):
                audio_path = user_input.split(" ", 1)[1].strip().strip('"').strip("'")
                print(f"🎙️ Transcribing audio via Groq Whisper ({audio_path})...")
                try:
                    result = chef.voice_chat(audio_path)
                    print(f"You (transcribed): {result['user_text']}")
                    print(f"Tom: {result['reply']}\n")
                except Exception as err:
                    print(f"❌ Error transcribing audio: {err}\n")
                continue

            # Standard text chat
            response = chef.chat(user_input)
            print(f"\nTom: {response}\n")

        except (KeyboardInterrupt, EOFError):
            print("\nTom: Cheeeeeeeef ! À plus tard !")
            break


if __name__ == "__main__":
    main()

