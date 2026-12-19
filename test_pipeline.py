"""Offline checks: no Gemini, no AWS. Run: python test_pipeline.py"""
import json, subprocess, tempfile
from pathlib import Path

import pipeline as p
import recipe as r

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
        {"text": "Cook", "evidence": [seen("2:08")], "done_when": {"text": "ghee rises", "evidence": [said("2:19", "घी ऊपर आ जाए")]}},
        {"text": "Rest an hour", "evidence": [said("3:00", "एक घंटा रख दो")], "done_when": {"text": "cold", "evidence": []}},
    ],
    "notes": [{"text": "made up", "evidence": [said("0:10", "ये कैप्शन गलत है")]}],
    "doubts": [{"about": "vinegar", "why": "only a little", "our_guess": "", "question_hi": "सिरका कितना?", "evidence": []},
               {"about": "sugar", "why": "x", "our_guess": "", "question_hi": "चीनी कितनी?", "evidence": []},
               {"about": "flame", "why": "heat unclear", "our_guess": "medium", "question_hi": "आँच कैसी?", "evidence": [seen("2:08")]}],
}


def finished():
    return r.finish(json.loads(json.dumps(DRAFT)), TALK, [], [{"time": "2:08"}], [])


def test_claims_are_checked():
    out = finished()
    i = {x["name"]: x for x in out["ingredients"]}
    assert i["sugar"]["source"] == "said" and i["sugar"]["evidence"][0]["time"] == "0:31", i["sugar"]
    assert i["salt"]["amount"] == "ask Dadi" and i["salt"]["evidence"] == [], "invented quote must be removed"
    assert i["ghee"]["amount"] == "about 2 to 4 tbsp" and i["ghee"]["ml"] == [30, 60]
    assert i["khoya"]["source"] == "unknown" and i["vinegar"]["source"] == "unknown"
    assert out["notes"] == [] and out["steps"][0]["done_when"] and out["steps"][1]["done_when"] is None


def test_numbers_must_match():
    assert r.find_quote("ब्राउन शुगर ये डेढ़ कप ली है", 30, TALK, []) == 30
    assert r.find_quote("ब्राउन शुगर ये ढाई कप ली है", 30, TALK, []) is None, "changed number"
    assert r.numbers("पाँच-छह इलायची") == [5, 6] and r.numbers("1,500 ग्राम") == [1500] and r.numbers("एक कप") == [1]
    assert not r.has_amount("थोड़ा सा सिरका") and not r.has_amount("एक बार चलाओ")
    d = json.loads(json.dumps(DRAFT))
    d["ingredients"], d["doubts"] = [ing("sugar", 3, 3, "cup", said("0:30", "डेढ़ कप ली है"))], []
    q = [x for x in r.finish(d, TALK, [], [], [])["ask_dadi"] if x["kind"] == "amount"]
    assert len(q) == 1 and "does not match" in q[0]["why"]


def test_every_doubt_is_asked():
    q = {d["about"]: d for d in finished()["ask_dadi"]}
    assert set(q) == {"vinegar", "salt", "ghee", "khoya", "cup", "flame", "step 2"}, set(q)
    assert q["vinegar"]["question_hi"] == "सिरका कितना?" and q["ghee"]["our_guess"] == "about 2 to 4 tbsp"
    assert len({d["id"] for d in q.values()}) == len(q) and all(d["question_hi"] for d in q.values())


def test_answers():
    out = finished()
    ids = {d["about"]: d["id"] for d in out["ask_dadi"]}
    r.dadi_answered(out, ids["cup"], "200 ml", 200)
    r.dadi_answered(out, ids["vinegar"], "दो चम्मच", 2, unit="tsp")
    r.dadi_answered(out, ids["flame"], "धीमी आँच")
    i = {x["name"]: x for x in out["ingredients"]}
    assert i["sugar"]["ml"] == [300, 300] and i["vinegar"]["ml"] == [10, 10] and i["vinegar"]["source"] == "dadi"
    assert len(out["ask_dadi"]) == 4 and "धीमी" in out["notes"][0]["text"]


def test_moments():
    got = p.moments(W("अब थोड़ा सा घी डालो", 20), [step("00:21", "ghee"), step("01:00", "milk", "2 cups")])
    assert len(got) == 1 and got[0]["t"] == 20.5 and got[0]["hint"]["ingredient"] == "ghee", got
    assert len(p.moments(W("ज़रा नमक"), [])) == 1 == len(p.moments(W("जरा नमक"), []))
    got = p.moments([w for n in range(12) for w in W("थोड़ा", n * 10)], [step("05:00", "salt")])
    assert len(got) == p.MAX_ZOOMS and got[-1]["hint"]["ingredient"] == "salt", "ingredient must survive the cap"
    assert p.moments([], []) == [] == p.number_windows([])


def test_full_run_and_cache():
    calls = []

    def fake(model, parts, shape, tries=3):
        calls.append(model)
        if shape is p.Look:
            if model != p.FAST and "sugar" in parts[-1]["text"]:
                raise RuntimeError("quota")
            return {"ingredient": "x", "estimate": "1 tsp", "confidence": "high"}
        if shape == list[p.Heard]:
            return [{"clip": 0, "heard": "डेढ़ कप घी"}]
        return [step("00:02", "ghee"), step("00:11", "sugar")]

    class S3:
        def __getattr__(self, _):
            return lambda *a, **k: None
    p.gemini, p.aws = fake, lambda _: S3()
    p.transcribe = lambda v, j: W("अब इतना सा घी 1.5 कप", 2)
    p.draft_recipe = lambda *a: {"title": {"text": "t", "evidence": [seen("0:02")]}, "notes": [], "doubts": [], "steps": [],
                                 "ingredients": [ing("ghee", 1.5, 1.5, "cup", said("0:03", "डेढ़ कप घी"))]}
    with tempfile.TemporaryDirectory() as d:
        p.RESULTS = Path(d)
        for size, ext in (("360x640", "mov"), ("640x360", "webm")):
            calls.clear()
            src = f"{d}/a.{ext}"
            codec = ["-c:v", "libvpx", "-c:a", "libopus"] if ext == "webm" else []
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={size}:rate=10:duration=14",
                            "-f", "lavfi", "-i", "sine=duration=14", *codec, src], check=True)
            out = p.main(src)
            assert [c["model"] for c in out["closeups"]] == [p.DEEP, p.FAST]
            assert out["closeups"][1]["confidence"] == "low", "fallback must not look certain"
            assert out["recipe"]["ingredients"][0]["source"] == "said", "quote from the second listen counts"
            photos = [c for x in out["closeups"] for c in x["photos"]] + [e["photo"] for e in r.all_evidence(out["recipe"])]
            assert len(photos) >= 8 and all((Path(d) / out["job"] / f).exists() for f in photos)
            assert calls[0] == p.DEEP, "the best model watches the whole video first"
            assert all(m in calls for m in p.WATCHERS), "every model gets a try before Lite"
            n = len(calls)
            p.main(src)
            assert len(calls) == n, "a rerun must not call Gemini"


def test_schemas_are_self_contained():
    for shape in (p.Look, list[p.Moment], list[p.Heard], r.Draft):
        json.dumps(p.TypeAdapter(shape).json_schema())


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("PASS", name)
