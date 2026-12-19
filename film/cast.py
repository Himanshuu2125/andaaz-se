import sys, time
from tts import speak
D = "Say in Hindi, as a real 72 year old North Indian grandmother chatting at her stove. Soft, relaxed, warm, matter of fact, with a small smile. Normal everyday voice, not theatrical, not raspy, not a cartoon: "
G = "Say in Hindi, as her real 22 year old granddaughter, playful and a little exasperated, normal everyday voice: "
L = {"d1": ("Gacrux", D+"घी? बस, इतना सा।"), "g1": ("Leda", G+"अरे दादी, इतना मतलब कितना?"), "d2": ("Gacrux", D+"अंदाज़ से, बेटा!"), "g2": ("Leda", G+"दादी, चीनी कितनी डाली थी?"), "d3": ("Gacrux", D+"एक कटोरी, बेटा।")}
for k in sys.argv[2:]:
    try: print(k, round(speak(sys.argv[1], *L[k], f"public/cast/{k}.wav"), 2), flush=True)
    except Exception as e: print(k, str(e)[:60], getattr(e, "read", lambda: b"")()[:160]); time.sleep(3)
