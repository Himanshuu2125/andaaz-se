"""Offline checks: no Gemini, no AWS. Run: python -m tests.test_pipeline"""
import json, os, subprocess, tempfile
from pathlib import Path

from pydantic import TypeAdapter

import app
from andaaz import aws, gemini, look, people, pipeline, writer
from andaaz import recipe as r

W = lambda text, t=0.0: [{"t": t + i * 0.5, "w": w} for i, w in enumerate(text.split())]
step = lambda t, name, said="": {"t": t, "ingredient": name, "spoken_amount": said, "caption_amount": ""}
said = lambda t, q: {"kind": "said", "time": t, "quote": q}
seen = lambda t: {"kind": "seen", "time": t, "quote": ""}
ing = lambda name, lo, hi, unit, *ev: {"name": name, "name_hi": name, "min": lo, "max": hi, "unit": unit, "evidence": list(ev)}

TALK = W("ब्राउन शुगर ये डेढ़ कप ली है", 30) + W("थोड़ा सा सिरका डाला", 46) + W("घी ऊपर आ जाए", 139)
DRAFT = {
    "title": {"text": "Halwa", "evidence": [seen("2:08")]},
    "ingredients": [
        ing("sugar", 1.5, 1.5, "cup", said("0:30", "डेढ कप ली है।")),          # nukta and danda differ
        ing("vinegar", None, None, "none", said("0:46", "थोड़ा सा सिरका")),
        ing("salt", 2, 2, "tsp", said("1:00", "दो चम्मच नमक डालो")),           # she never said this
        ing("ghee", 4, 2, "tbsp", seen("2:10")),                                # range the wrong way round
        ing("khoya", 1, 1, "katori", seen("9:00")),                             # nothing happens at 9:00
    ],
    "steps": [
        {"text": "Cook", "safety": "Hot ghee spits.", "evidence": [seen("2:08")], "done_when": {"text": "ghee rises", "evidence": [said("2:19", "घी ऊपर आ जाए")]}},
        {"text": "Rest an hour", "safety": "", "evidence": [said("3:00", "एक घंटा रख दो")], "done_when": {"text": "cold", "evidence": []}},
    ],
    "notes": [{"text": "made up", "evidence": [said("0:10", "ये कैप्शन गलत है")]}],
    "doubts": [{"about": "vinegar", "why": "only a little", "our_guess": "", "question_hi": "सिरका कितना?", "question_en": "How much vinegar?", "evidence": []},
               {"about": "sugar", "why": "x", "our_guess": "", "question_hi": "चीनी कितनी?", "question_en": "How much sugar?", "evidence": []},
               {"about": "flame", "why": "heat unclear", "our_guess": "medium", "question_hi": "आँच कैसी?", "question_en": "How hot?", "evidence": [seen("2:08")]}],
}


def finished():
    return r.finish(json.loads(json.dumps(DRAFT)), TALK, [], [{"time": "2:08"}], [])


def test_claims_are_checked():
    out = finished()
    i = {x["name"]: x for x in out["ingredients"]}
    assert i["sugar"]["source"] == "said" and i["sugar"]["evidence"][0]["time"] == "0:31", i["sugar"]
    assert i["salt"]["amount"] == "ask Dadi" and i["salt"]["evidence"] == [], "invented quote must be removed"
    assert i["ghee"]["amount"] == "about 2 to 4 tbsp"
    assert i["khoya"]["source"] == "unknown" and i["vinegar"]["source"] == "unknown"
    assert out["notes"] == [] and out["steps"][0]["done_when"] and out["steps"][1]["done_when"] is None
    assert out["steps"][0]["safety"] == "Hot ghee spits."


def test_numbers_must_match():
    assert r.find_quote("ब्राउन शुगर ये डेढ़ कप ली है", 30, TALK, []) == 30
    assert r.find_quote("ब्राउन शुगर ये ढाई कप ली है", 30, TALK, []) is None, "changed number"
    assert r.numbers("पाँच-छह इलायची") == [5, 6] and r.numbers("1,500 ग्राम") == [1500] and r.numbers("एक कप") == [1] and r.numbers("वन किलो दूध") == [1]
    assert not r.has_amount("थोड़ा सा सिरका") and not r.has_amount("एक बार चलाओ")
    assert r.amounts("एक हज़ार पाँच सौ ग्राम") == [(1500, "g")] and r.amounts("साढ़े तीन कप") == [(3.5, "cup")] and r.amounts("1/2 cup") == [(.5, "cup")]
    assert r.amounts("दो बड़े चम्मच") == [(2, "spoon")] and r.amounts("पाव किलो") == [(.25, "kg")] and r.numbers("बारह काजू") == [12]
    for lo, hi, unit, quote, right in (
            (1.5, 1.5, "cup", "डेढ़ कप", True), (1.5, 1.5, "tbsp", "डेढ़ कप", False), (1.5, 10, "cup", "डेढ़ कप", False),
            (7, 7, "cup", "साढ़े तीन कप", False), (2, 2, "cup", "दो मिनट", False), (1, 1, "piece", "एक प्याज", True), (500, 500, "g", "पाँच सौ ग्राम", True),
            (1.5, 1.5, "kg", "एक हज़ार पाँच सौ ग्राम", True), (2, 3, "tbsp", "दो तीन चम्मच", True), (5, 6, "piece", "पाँच-छह इलायची", True)):
        assert r.agrees(ing("x", lo, hi, unit, said("0:30", quote))) == right, (lo, hi, unit, quote)
    d = json.loads(json.dumps(DRAFT))
    d["ingredients"], d["doubts"] = [ing("sugar", 3, 3, "cup", said("0:30", "डेढ़ कप ली है"))], []
    out = r.finish(d, TALK, [], [], [])
    assert out["ingredients"][0]["amount"] == "ask Dadi" and "could not be sure" in out["ask_dadi"][0]["why"]


def test_her_unit_wins():
    milk = ing("milk", 1, 1, "litre", said("0:30", "वन किलो दूध"))
    assert r.agrees(r.her_unit(milk)) and r.her_unit(milk)["unit"] == "kg"
    for bad in (ing("x", 2, 2, "cup", said("0:30", "दो मिनट")), ing("x", 3, 3, "cup", said("0:30", "डेढ़ कप")), ing("x", 1.5, 10, "tbsp", said("0:30", "डेढ़ कप"))):
        assert not r.agrees(r.her_unit(bad)), bad


def test_not_and_captions():
    assert r.find_quote("नमक डालना है", 5, W("नमक नहीं डालना है", 5), []) is None, "she said not to"
    caption = [{"kind": "caption", "time": "1:01", "quote": "1/2 cup"}]
    assert r.check(caption, [], [], [], ["1/2 Cup"]) and not r.check(caption, [], [], [], ["9 cups"])


def test_every_doubt_is_asked():
    q = {d["about"]: d for d in finished()["ask_dadi"]}
    assert set(q) == {"vinegar", "salt", "ghee", "khoya", "cup", "flame", "step 2"}, set(q)
    assert q["vinegar"]["question_hi"] == "सिरका कितना?" and q["ghee"]["our_guess"] == "about 2 to 4 tbsp"
    assert len({d["id"] for d in q.values()}) == len(q) and all(d["question_hi"] and d["question_en"] for d in q.values())


def test_better_proven_draft_wins():
    facts = (TALK, [], [{"time": "2:08"}], [])
    worse = json.loads(json.dumps(DRAFT))
    worse["ingredients"][0]["evidence"] = [said("0:30", "दो किलो चीनी")]
    assert 0 < r.kept(worse, *facts) < r.kept(DRAFT, *facts) < 1


def test_moments():
    got = look.moments(W("अब थोड़ा सा घी डालो", 20), [step("00:21", "ghee"), step("01:00", "milk", "2 cups")])
    assert len(got) == 1 and got[0]["t"] == 20.5 and got[0]["hint"]["ingredient"] == "ghee", got
    assert len(look.moments(W("ज़रा नमक"), [])) == 1 == len(look.moments(W("जरा नमक"), []))
    got = look.moments([w for n in range(12) for w in W("थोड़ा", n * 10)], [step("05:00", "salt")])
    assert len(got) == look.MAX_ZOOMS and got[-1]["hint"]["ingredient"] == "salt", "ingredient must survive the cap"
    assert look.moments([], []) == [] == look.number_windows([])


def test_busy_model_is_asked_again():
    real, calls = gemini.ask, []

    def fake(model, parts, shape, tries=3):
        calls.append(model)
        if model == gemini.DEEP:
            raise RuntimeError("limit used up")
        if len(calls) < 4:
            raise gemini.Busy("busy")
        return "ok"
    gemini.ask = fake
    assert gemini.best([], None, waits=(0, 0, 0)) == ("gemini-3.8-flash", "ok")
    assert calls.count(gemini.DEEP) == 1 and gemini.FAST not in calls
    gemini.ask = real


def test_full_run_and_cache():
    calls = []

    def fake(model, parts, shape, tries=3):
        calls.append(model)
        if shape == list[look.Look]:
            if model != gemini.FAST:
                raise RuntimeError("quota")
            return [{"moment": n, "ingredient": "x", "estimate": "1 tsp", "confidence": "high"} for n in (2, 1)]
        if shape == list[look.Heard]:
            return [{"clip": 0, "heard": "डेढ़ कप घी"}]
        return [step("00:02", "ghee"), step("00:11", "sugar")]

    class S3:
        def __getattr__(self, _):
            return lambda *a, **k: None
    gemini.ask, aws.client = fake, lambda _: S3()
    aws.transcribe = lambda v, j: W("अब इतना सा घी 1.5 कप और फिर थोड़ा चलाते रहना है", 2)
    draft = {"title": {"text": "t", "evidence": [seen("0:02")]}, "notes": [], "doubts": [], "steps": [],
             "ingredients": [ing("ghee", 1.5, 1.5, "cup", said("0:03", "डेढ़ कप घी"))]}
    writer.write = lambda evidence: {"first": draft, "problems": [], "second": None}
    stages = []
    with tempfile.TemporaryDirectory() as d:
        pipeline.RESULTS = Path(d)
        for size, ext in (("360x640", "mov"), ("640x360", "webm")):
            calls.clear()
            src = f"{d}/a.{ext}"
            codec = ["-c:v", "libvpx", "-c:a", "libopus"] if ext == "webm" else []
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=10:duration=14",
                            "-f", "lavfi", "-i", "sine=duration=14", *codec, src], check=True)
            out = pipeline.main(src, tell=stages.append)
            assert stages[-5:] == ["prepare", "listen", "watch", "look", "write"]
            closeups = sum((json.loads(f.read_text()) for f in sorted((Path(d) / out["job"]).glob("look-*.json"))), [])
            assert [(c["time"], c["model"]) for c in closeups] == [("0:02", gemini.FAST), ("0:11", gemini.FAST)] and calls.count(gemini.FAST) == 2, "one request for both moments"
            assert closeups[0]["confidence"] == closeups[1]["confidence"] == "low", "fallback must not look certain"
            assert out["recipe"]["ingredients"][0]["source"] == "said", "quote from the second listen counts"
            photos = [p.name for p in (Path(d) / out["job"]).glob("*-?.jpg")] + [e["photo"] for e in r.all_evidence(out["recipe"])]
            assert len(photos) >= 8 and all((Path(d) / out["job"] / f).exists() for f in photos)
            assert calls[0] == gemini.DEEP, "the best model watches the whole video first"
            assert all(m in calls for m in gemini.MODELS), "every model gets a try before Lite"
            n = len(calls)
            pipeline.main(src)
            assert len(calls) == n, "a rerun must not call Gemini"


def test_schemas_are_self_contained():
    for shape in (list[look.Look], list[look.Moment], list[look.Heard], r.Draft, writer.Review):
        json.dumps(TypeAdapter(shape).json_schema())


def test_app_guards():
    saved = {}
    aws.load_json, aws.save_json = saved.get, saved.__setitem__
    started = set()
    real = gemini.key

    def missing():
        raise KeyError("no key")
    people.who = {"good": "amma"}.get
    people.claim = lambda person, job: None if not job.endswith("ef") else job not in started and not started.add(job)
    post = lambda path, body, token="Bearer good": app.answer("POST", path, json.dumps(body).encode(), token)[0]
    mine = {"id": "web-0123456789abcdef"}
    assert post("/api/upload", {}, "") == post("/api/upload", {}, "Bearer bad") == post("/api/start", mine, "") == 401
    assert post("/api/start", {"id": "../x"}) == post("/api/start", {"id": "web-0123456789abcd00"}) == 404, "only your own upload"
    gemini.key = missing
    assert post("/api/upload", {}) == 503, "no AI key: say so before taking a video"
    gemini.key = lambda: "x"
    ran, app.work = [], lambda job, person: ran.append((job, person))
    for _ in range(2):
        assert post("/api/start", mine) == 200
    assert ran == [("web-0123456789abcdef", "amma")], "a second click must not run it twice"

    def full(person, job):
        raise people.LimitReached("enough for today")
    people.use_one = full
    assert post("/api/upload", {}) == 429
    gemini.key = real
    get = lambda path: app.answer("GET", path, b"")[0]
    assert get("/") == get("/app.js") == 200 and get("/../.env") == get("/../app.py") == get("/api/recipe/dadi-0000000000") == 404
    assert app.answer("POST", "/api/start", b"[]", "Bearer good")[0] == 400 == app.answer("POST", "/api/start", b"{", "Bearer good")[0]
    out = app.handler({"rawPath": "/app.css", "requestContext": {"http": {"method": "GET"}}}, None)
    assert out["statusCode"] == 200 and out["headers"]["Content-Type"] == "text/css"


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("PASS", name)
