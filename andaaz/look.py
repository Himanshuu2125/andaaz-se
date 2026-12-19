"""Find the moments where her words are not enough, and look at them closely."""
import re, shutil, tempfile, time
from typing import Literal, Optional

from pydantic import BaseModel, Field

from . import gemini, video
from .log import log
from .recipe import MEASURES, plain, seconds, stamp

MAX_ZOOMS = 8
VAGUE = ("इतना", "इतनी", "इतने", "थोड", "जरा", "अंदाज", "चुटकी", "मुट्ठी", "जब तक", "हिसाब से", "ऐसे ही", "ऐसा हो")


def timed(words):
    return "\n".join(f"{stamp(words[i]['t'])} " + " ".join(w["w"] for w in words[i:i + 12]) for i in range(0, len(words), 12))


def spoken(words, a, b):
    return " ".join(w["w"] for w in words if a <= w["t"] <= b)


# ---------- the whole video ----------
class Moment(BaseModel):
    t: str = Field(description="MM:SS")
    ingredient: str = Field(description="Simple English name")
    spoken_amount: str = Field(description="Amount she SAYS, or empty")
    caption_amount: str = Field(description="Amount in on-screen text, or empty")


MAP_PROMPT = """Home cooking video, with a transcript of the Hindi speech (automatic, may have errors).
List every moment an ingredient goes into the pan or bowl, in order. Take the time from the picture.
If two things go in at different moments, make two items with their own times.
spoken_amount: the number she gives for that ingredient ANYWHERE in the transcript, often in the introduction. "A little" is not a number.
Do not invent anything.

TRANSCRIPT
"""


def watch(small, words):
    model, steps = gemini.best([{"type": "video", "data": gemini.b64(small), "mime_type": "video/mp4"},
                         {"type": "text", "text": MAP_PROMPT + timed(words)}], list[Moment])
    log(f"{model}: {len(steps)} moments")
    return steps


# ---------- which timestamps need a close look ----------
def moments(words, steps):
    found = [{"t": seconds(s["t"]), "why": f"{s['ingredient']} added, no amount spoken", "hint": s}
             for s in steps if not s.get("spoken_amount")]
    for i, w in enumerate(words):
        near = plain(" ".join(x["w"] for x in words[i:i + 2]))
        hit = next((v for v in VAGUE if near.startswith(plain(v))), None)
        if hit:
            found.append({"t": w["t"], "why": f"she said '{spoken(words, w['t'], w['t'] + 2)}'", "hint": None})
    merged = []
    for f in sorted(found, key=lambda f: f["t"]):
        if merged and f["t"] - merged[-1]["t"] < 6:
            merged[-1]["why"] += "; " + f["why"]
            merged[-1]["hint"] = merged[-1]["hint"] or f["hint"]
        else:
            merged.append(dict(f))
    if len(merged) > MAX_ZOOMS:
        # an ingredient going in matters more than a loose "thoda" in conversation
        keep = sorted(merged, key=lambda m: m["hint"] is None)[:MAX_ZOOMS]
        log("too many moments, skipping", [stamp(m["t"]) for m in merged if m not in keep])
        merged = [m for m in merged if m in keep]
    return merged


# ---------- close look: clip + sharp stills ----------
class Look(BaseModel):
    ingredient: str
    container: str = Field(description="Such as steel katori, tablespoon, hand")
    times_added: Optional[int]
    estimate: str = Field(description="A range in kitchen measures, or empty if not visible")
    confidence: Literal["high", "medium", "low"] = Field(description="high only if container size AND fullness are clearly visible")
    evidence: str = Field(description="One English sentence on what is visible")
    conflict: str = Field(description="How on-screen text disagrees with the picture, or empty")


ZOOM_PROMPT = """One moment from a home cooking video: a short clip, then sharp still photos from it in time order.
Why we are looking: {why}. Speech near this moment (automatic transcript, may have errors): "{speech}"
Use the stills to judge the container and how full it is, and the clip for how many times it is added.
Compare the container with something of known size, such as her hand, a spoon or the pan. Give a range. Never hide a guess."""


def look_closer(source, words, duration, m, folder):
    a, b = max(0, m["t"] - 4), min(duration, m["t"] + 7)
    start = time.time()
    with tempfile.TemporaryDirectory() as d:
        clip = f"{d}/clip.mp4"
        video.cut_clip(source, a, b, clip)
        stills = []
        for n, p in enumerate(video.sharpest(source, a, b, d)):
            stills.append(folder / f"{int(m['t']):04d}-{n}.jpg")
            shutil.copy(p, stills[-1])
        parts = [{"type": "video", "data": gemini.b64(clip), "mime_type": "video/mp4",
                  "processing": {"type": "static", "fps": 3}}]
        parts += [{"type": "image", "data": gemini.b64(p), "mime_type": "image/jpeg"} for p in stills]
        parts.append({"type": "text", "text": ZOOM_PROMPT.format(why=m["why"], speech=spoken(words, a, b))})
        used, r = gemini.best(parts, Look)
        if used == gemini.FAST:
            r["confidence"] = "low"  # the fast model misjudged amounts in our tests
    log(f"look closer {stamp(m['t'])} {time.time() - start:.0f}s: {r.get('ingredient')} | {r.get('estimate')} | {r.get('confidence')}")
    return {"time": stamp(m["t"]), "why": m["why"], "speech": spoken(words, a, b), "hint": m["hint"], "model": used,
            "photos": [p.name for p in stills], **r}


# ---------- second listen where numbers are spoken ----------
class Heard(BaseModel):
    clip: int
    heard: str


def number_windows(words):
    """Seconds where a digit or a measure is spoken, merged into short clips."""
    out = []
    for w in words:
        if re.search(r"\d", w["w"]) or plain(w["w"]) in MEASURES:
            a, b = max(0, w["t"] - 3), w["t"] + 2.5
            if out and a <= out[-1]["end"] and b - out[-1]["start"] <= 20:
                out[-1]["end"] = b
            else:
                out.append({"start": a, "end": b})
    return out


def listen_again(source, words):
    windows = number_windows(words)
    if not windows:
        return []
    with tempfile.TemporaryDirectory() as d:
        parts = []
        for n, w in enumerate(windows):
            video.cut_audio(source, w["start"], w["end"], f"{d}/{n}.wav")
            parts += [{"type": "text", "text": f"Clip {n}:"}, {"type": "audio", "data": gemini.b64(f"{d}/{n}.wav"), "mime_type": "audio/wav"}]
        parts.append({"type": "text", "text": "Write down each clip word for word in Devanagari. Write number words exactly as "
                      "spoken (डेढ़, आधा, ढाई), never as digits. Write [unclear] for anything you cannot hear."})
        try:
            got = {h["clip"]: h["heard"] for h in gemini.ask(gemini.FAST, parts, list[Heard])}
        except Exception as e:  # a bonus check, the recipe can be written without it
            log(f"second listen skipped ({str(e)[:80]})")
            return []
    log(f"listened again to {len(windows)} clips with numbers")
    return [{**w, "heard": got.get(n, ""), "transcribe": spoken(words, w["start"], w["end"])} for n, w in enumerate(windows)]
