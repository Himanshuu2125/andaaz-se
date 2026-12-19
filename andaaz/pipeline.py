"""Cooking video in, checked recipe out.

1. Amazon S3 and Transcribe  : keep the video, and turn her Hindi into words with times
2. Gemini                    : watches the whole video and lists when each ingredient goes in
3. Gemini                    : looks closely (clip and sharp stills) only where her words are not enough
4. Gemini                    : listens again to the seconds where a number is spoken
5. Two Strands agents        : one writes the recipe, one reads it like a first-time cook
6. recipe.py                 : plain code checks every quote and collects the doubts for Dadi

Run: python -m andaaz.pipeline video.mp4
"""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

from . import aws, look, video, writer
from .log import log
from .recipe import all_evidence, finish, kept, stamp

MAX_MINUTES = 15


class CannotRead(Exception):
    """The message is shown to the person who added the video."""


def check_length(path):
    try:
        minutes = video.length(path) / 60
    except ValueError:  # some recordings do not say how long they are until they are converted
        return
    if minutes > MAX_MINUTES:
        raise CannotRead(f"That video is {minutes:.0f} minutes long. Please add one under {MAX_MINUTES} minutes.")


RESULTS = Path(os.getenv("RESULTS", Path(__file__).parent.parent / "results"))


def cached(path, make):
    """Each stage is saved, so a rerun of the same video only repeats what failed and saves Gemini's free quota."""
    if path.exists():
        return json.loads(path.read_text())
    value = make()
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1))
    return value


def add_photos(recipe, source, duration, folder):
    """A photo for every timestamp, so the site can show where each thing came from."""
    for e in all_evidence(recipe):
        e["photo"] = f"at-{int(e['t']):04d}.jpg"
        if not (folder / e["photo"]).exists():
            video.photo(source, min(e["t"], max(0, duration - 0.5)), folder / e["photo"])


def main(path, job=None, tell=lambda stage: None):
    """tell(stage) is called as each stage starts, so the site can show progress."""
    path = Path(path)
    job = job or "dadi-" + hashlib.sha256(path.read_bytes()).hexdigest()[:10]
    folder = RESULTS / job
    folder.mkdir(parents=True, exist_ok=True)
    web, small = folder / "video.mp4", folder / "small.mp4"
    tell("prepare")
    try:
        check_length(path)
    except subprocess.CalledProcessError:
        raise CannotRead("We could not open that file as a video.") from None
    if not small.exists():  # one known format, whatever the phone or browser saved
        # a light file with a full picture every 2 seconds or so, so jumping around is quick on a slow connection
        video.convert(path, web, 720, "-preset", "veryfast", "-crf", "28", "-maxrate", "1000k", "-bufsize", "2000k", "-g", "60", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart")
        video.convert(path, small, 360, "-r", "5", "-crf", "30", "-c:a", "aac", "-b:a", "48k")
    check_length(web)
    duration = video.length(web)
    log(f"{job}: {duration:.0f}s video")

    tell("listen")
    words = cached(folder / "words.json", lambda: aws.transcribe(web, job))
    if len(words) < 10:
        raise CannotRead("We could not hear her talking in this video.")
    tell("watch")
    steps = cached(folder / "moments.json", lambda: look.watch(small, words))
    todo = look.moments(words, steps)
    log("close looks at", [stamp(m["t"]) for m in todo])
    tell("look")
    groups = [todo[i:i + look.TOGETHER] for i in range(0, len(todo), look.TOGETHER)]
    with ThreadPoolExecutor(2) as ex:
        closeups = sum(ex.map(lambda g: cached(folder / f"look-{int(g[0]['t']):04d}.json",
                                               lambda: look.look_closer(web, words, duration, g, folder)), groups), [])
    relisten = cached(folder / "relisten.json", lambda: look.listen_again(web, words))
    tell("write")
    drafts = cached(folder / "drafts.json", lambda: writer.write(writer.evidence_text(words, relisten, steps, closeups)))

    # keep the corrected draft, unless the code could prove less of it than of the first one
    facts = (words, relisten, closeups, steps)
    best = drafts["first"]
    if drafts["second"] and kept(drafts["second"], *facts) >= kept(best, *facts):
        best = drafts["second"]
    recipe = finish(best, *facts)
    add_photos(recipe, web, duration, folder)
    log(f"recipe ready, {len(recipe['ask_dadi'])} questions for Dadi")

    photos = sorted({e["photo"] for e in all_evidence(recipe)})
    s3 = aws.client("s3")
    for p in photos:
        s3.upload_file(str(folder / p), aws.BUCKET, f"results/{job}/{p}", ExtraArgs={"ContentType": "image/jpeg"})
    out = {"job": job, "length": duration, "recipe": recipe, "photos": photos, "problems_fixed": len(drafts["problems"]) if best is not drafts["first"] else 0}
    (folder / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    aws.save_json(f"results/{job}/result.json", out)
    log(f"saved {folder} and S3")
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1])["recipe"], ensure_ascii=False, indent=1))
