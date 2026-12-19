import sys, pathlib, subprocess, time
from tts import speak
N = "Say as a young Indian woman with a natural Indian English accent narrating a big upbeat phone launch advert: bright, smiling, confident, quick, with real energy and punch. Do not rush the last word. Text: "
D = "Say in Hindi as a warm, funny 75 year old Indian grandmother, slightly raspy elderly voice, casual, amused: "
L = {"1": (N, "Ask any dadi: how much ghee?"), "2": (D, "बस... इतना सा!"), "3": (N, "She's never measured a thing. So nobody else can make it!"),
 "4": (N, "So we built something that listens to her, watches her hands, and writes it all down."),
 "5": (N, "Tap any line, and you're right back at the moment she said it. Or showed it!"),
 "6": (N, "Not sure? It doesn't guess. It asks her!"), "6b": (D, "एक कटोरी, बेटा!"),
 "7": (N, "Her video lands in Amazon S3. Amazon Transcribe turns her Hindi into words, each with its own time."),
 "8": (N, "Gemini zooms in on the moments that matter. And a Strands agent writes the recipe, checking every quote."),
 "9": (N, "Her hands. Her words. Her recipe. Now, yours too!")}
o = pathlib.Path("public/vo2"); o.mkdir(parents=True, exist_ok=True)
for k, (st, t) in L.items():
    out = o / f"{k}.wav"
    if out.exists(): continue
    for m in ("gemini-3.1-flash-tts-preview",):
        try: speak(m, "Gacrux" if st is D else "Laomedeia", st + t, "/tmp/_v.wav" if False else str(o / "raw.wav")); break
        except Exception as e: print(k, m, str(e)[:80], getattr(e, "read", lambda: b"")()[:160]); time.sleep(3)
    else: continue
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",str(o/"raw.wav"),"-af","silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-16:TP=-2,aresample=48000",str(out)])
    print(k, m, subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(out)]).decode().strip(), flush=True)
