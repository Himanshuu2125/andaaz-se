"""Version 3 voices. Narrator reads the whole script in one take, so the tone carries across lines."""
import sys, pathlib, time, subprocess
from tts import speak
M = "gemini-3.1-flash-tts-preview"; o = pathlib.Path("public/cast")
SCRIPT = ["Every family has that one recipe nobody ever wrote down.", "So we built something that listens to her, watches her hands, and writes it all down.",
 "Tap any line, and you're back at the moment she said it. Or showed it.", "Some steps, she never made clear. It flags those, so you can just ask her.",
 "Her video goes to Amazon S3. Amazon Transcribe turns her Hindi into words, each one with its own time.",
 "Gemini looks closely at the moments that matter. A Strands agent writes the recipe, and every quote gets checked.", "Her hands. Her words. Her recipe. Now, yours too."]
DIR = "Read this as a real young Indian person, with an easy, natural urban Indian English accent, telling a friend about something they love. Warm, alive, a smile in the voice, varied rhythm, small natural stresses. Never like an announcer, never salesy. Keep it moving. Leave a clear two second silence between paragraphs.\n\n"
if __name__ == "__main__":
    for v in sys.argv[1:]:
        for k in range(3):
            try: print(v, round(speak(M, v, DIR + "\n\n".join(SCRIPT), str(o / f"{v}.wav")), 1), flush=True); break
            except Exception as e: print(v, str(e)[:80], getattr(e, "read", lambda: b"")()[:200]); time.sleep(8)
