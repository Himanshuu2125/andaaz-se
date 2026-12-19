"""Expressive narration with Gemini speech. Key comes from ../.env"""
import os, sys, json, base64, urllib.request, wave, pathlib
from dotenv import load_dotenv
load_dotenv(pathlib.Path(__file__).parent.parent / ".env"); K = os.environ["GEMINI_API_KEY"]; B = "https://generativelanguage.googleapis.com/v1beta/"
def call(path, body=None):
    r = urllib.request.Request(B + path, data=json.dumps(body).encode() if body else None, headers={"x-goog-api-key": K, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=120))
def speak(model, voice, text, out):
    d = call(f"models/{model}:generateContent", {"contents": [{"parts": [{"text": text}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}})
    pcm = base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    w = wave.open(out, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm); w.close(); return len(pcm) / 48000
if __name__ == "__main__":
    print([m["name"] for m in call("models?pageSize=300")["models"] if "tts" in m["name"]])
