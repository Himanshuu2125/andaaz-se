import sys, json, base64, urllib.request, subprocess
from tts import K, B
def ask(q, files, m="gemini-helium"):
    p = []
    for n, f in files:
        a = subprocess.check_output(["ffmpeg","-v","error","-i",f,"-ac","1","-b:a","96k","-f","mp3","-"])
        p += [{"type":"text","text":n}, {"type":"audio","data":base64.b64encode(a).decode(),"mime_type":"audio/mp3"}]
    r = urllib.request.Request(B+"interactions", data=json.dumps({"model":m,"input":p+[{"type":"text","text":q}]}).encode(), headers={"x-goog-api-key":K,"Content-Type":"application/json"})
    d = json.load(urllib.request.urlopen(r, timeout=200)); return "\n".join(c.get("text","") for s in d["steps"] for c in (s.get("content") or []) if c.get("text"))
if __name__ == "__main__": print(ask(sys.argv[1], [a.split("=") for a in sys.argv[2:]]))
