"""Recipe format, and the plain-code checks that keep it honest.

The model writes a Draft. finish() then checks every claim against the video's transcript and
close looks, gives it a real timestamp, and puts everything doubtful in recipe["ask_dadi"].
"""
import re, unicodedata
from difflib import SequenceMatcher
from typing import Literal, Optional

from pydantic import BaseModel, Field

Unit = Literal["tsp", "tbsp", "cup", "katori", "glass", "ladle", "handful", "pinch", "g", "kg", "ml", "litre", "piece", "none"]
VESSELS = {"cup": "कप", "katori": "कटोरी", "glass": "गिलास", "ladle": "कड़छी"}  # size differs in every home
NUMBERS = {"आधा": .5, "आधी": .5, "आधे": .5, "पौन": .75, "पौना": .75, "डेढ": 1.5, "ढाई": 2.5, "दो": 2, "तीन": 3, "चार": 4, "पाच": 5,
           "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6, "छ": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "छे": 6,
           "वन": 1, "टू": 2, "थ्री": 3, "फोर": 4, "फाइव": 5, "हाफ": .5,  # English numbers, common in Hindi speech
           "सवा": None, "साढे": None, "पौने": None}
MEASURES = set("कप चम्मच चमच कटोरी गिलास किलो ग्राम लीटर मुट्ठी चुटकी कडछी".split())
NEAR = 8  # seconds between a claim and the moment that proves it


# ---------- what the model writes ----------
class Evidence(BaseModel):
    kind: Literal["said", "seen", "caption"]
    time: str = Field(description="M:SS in the video")
    quote: str = Field(description="said: her exact words copied from the transcript. caption: the on-screen text. seen: empty")


class Claim(BaseModel):
    text: str
    evidence: list[Evidence]


class Ingredient(BaseModel):
    name: str
    name_hi: str = Field(description="Hindi name in Devanagari")
    min: Optional[float] = Field(description="Smallest likely amount as a number, null if unknown")
    max: Optional[float] = Field(description="Largest likely amount, same as min if she said one number, null if unknown")
    unit: Unit
    evidence: list[Evidence] = Field(description="Where the AMOUNT comes from first, then where it is added")


class Step(BaseModel):
    text: str = Field(description="Simple English a beginner can follow")
    done_when: Optional[Claim] = Field(description="Her own sign that this step is finished, null if she gives none")
    safety: str = Field(description="General kitchen safety a beginner needs at this step, or empty. The only place for knowledge that is not from the video")
    evidence: list[Evidence]


class Doubt(BaseModel):
    about: str = Field(description="Exactly an ingredient name, or a few words naming the step")
    why: str = Field(description="One short sentence: what is unclear")
    our_guess: str = Field(description="Best guess, or empty")
    question_hi: str = Field(description="One short simple Hindi question for her")
    question_en: str = Field(description="The same question in English")
    evidence: list[Evidence]


class Draft(BaseModel):
    title: Claim
    ingredients: list[Ingredient]
    steps: list[Step]
    notes: list[Claim] = Field(description="Places where a caption disagrees with her words or hands")
    doubts: list[Doubt]


# ---------- text ----------
def plain(text):
    """Drop the nukta and punctuation so थोड़ा/थोडा and 'कप।'/'कप' compare equal."""
    text = unicodedata.normalize("NFD", text).replace("\u093c", "")
    return re.sub(r"[।,.!?\"'“”…-]+(?=\s|$)|(?<!\S)[\"'“”…-]+", "", text).strip()


def numbers(text):
    """Numbers spoken in a phrase. None stands for साढ़े/सवा/पौने, which change the number after them."""
    ws = re.sub(r"(?<=\d),(?=\d)", "", plain(text)).replace("-", " ").split()
    out = [float(m) for w in ws for m in re.findall(r"\d+(?:\.\d+)?", w)] + [NUMBERS[w] for w in ws if w in NUMBERS]
    if "एक" in ws and any(w in MEASURES for w in ws):
        out.append(1.0)
    return out


def has_amount(quote):
    return bool(numbers(quote))


def agrees(i):
    """Does the amount written down match a number in her quotes (1500 g and 1.5 kg both count)?"""
    heard = [n for e in i["evidence"] if e["kind"] == "said" for n in numbers(e["quote"])]
    return None in heard or any(abs(x * k - n) < .01 for x in (i["min"], i["max"]) for n in heard for k in (1, 1000, .001))


def seconds(stamp):
    m, s = str(stamp).split(":")[-2:]
    return int(m) * 60 + float(s)


def stamp(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


# ---------- checking a claim ----------
def find_quote(quote, about, words, relisten):
    """Real time at which she said this, or None if she did not."""
    q, need = plain(quote).split(), set(numbers(quote))
    if not q:
        return None
    text, best = " ".join(q), (0.0, None)

    def consider(ws, time_at):
        nonlocal best
        for n in {max(1, len(q) - 1), len(q), len(q) + 1}:
            for i in range(max(1, len(ws) - n + 1)):
                if not need <= set(numbers(" ".join(ws[max(0, i - 1):i + n + 1]))):
                    continue  # nearly the same words but a different number is not the same claim
                score = SequenceMatcher(None, text, " ".join(ws[i:i + n])).ratio()
                score -= min(abs(time_at(i) - about), 60) / 1000  # same words twice: take the nearer one
                if score > best[0]:
                    best = (score, time_at(i))
    if words:
        consider([plain(w["w"]) for w in words], lambda i: words[min(i, len(words) - 1)]["t"])
    for r in relisten:
        ws = plain(r["heard"]).split()
        if ws:
            consider(ws, lambda i: r["start"] + (r["end"] - r["start"]) * i / len(ws))
    return best[1] if best[0] >= 0.75 else None


def check(evidence, words, relisten, looked):
    """Keep only evidence that really exists, with its true time."""
    good = []
    for e in evidence:
        try:
            t = seconds(e["time"])
        except (ValueError, TypeError):
            continue
        if e["kind"] == "said":
            t = find_quote(e["quote"], t, words, relisten)
        elif e["kind"] == "seen":
            t = min((x for x in looked if abs(x - t) <= NEAR), key=lambda x: abs(x - t), default=None)
        if t is not None:
            good.append({"kind": e["kind"], "t": round(t, 1), "time": stamp(t), "quote": e["quote"]})
    return good


def number(x):
    return f"{x:g}"


def amount_text(i):
    if i["min"] is None:
        return "ask Dadi"
    span = number(i["min"]) if i["min"] == i["max"] else f"{number(i['min'])} to {number(i['max'])}"
    unit = "" if i["unit"] in ("none", "piece") else " " + i["unit"]
    if i["unit"] in ("cup", "katori", "ladle", "handful", "litre", "glass", "pinch") and i["max"] > 1:
        unit += "es" if i["unit"] in ("glass", "pinch") else "s"
    return ("about " if i["source"] == "seen" else "") + span + unit


def kept(draft, words, relisten, closeups, moments):
    """Share of the draft's evidence that the code could prove. Used to choose between two drafts."""
    looked = [seconds(c["time"]) for c in closeups] + [seconds(m["t"]) for m in moments]
    lists = [x["evidence"] for x in [draft["title"], *draft["ingredients"], *draft["steps"], *draft["notes"], *draft["doubts"]]]
    total = sum(map(len, lists))
    return sum(len(check(e, words, relisten, looked)) for e in lists) / total if total else 0


def finish(draft, words, relisten, closeups, moments):
    """Draft -> recipe where everything has a checked timestamp and every doubt is in ask_dadi."""
    looked = [seconds(c["time"]) for c in closeups] + [seconds(m["t"]) for m in moments]
    ok = lambda ev: check(ev, words, relisten, looked)
    claim = lambda c: {"text": c["text"], "evidence": ok(c["evidence"])}
    doubts = []

    def doubt(kind, about, why, question, english, evidence, guess=""):
        same = next((d for d in doubts if d["about"] == about and d["kind"] == kind), None)
        if same is None:
            doubts.append({"id": f"q{len(doubts) + 1}", "kind": kind, "about": about, "why": why,
                           "our_guess": guess, "question_hi": question, "question_en": english, "evidence": evidence})

    ingredients = []
    for i in draft["ingredients"]:
        i = {**i, "evidence": ok(i["evidence"])}
        if i["min"] is None or i["max"] is None:
            i["min"] = i["max"] = i["min"] if i["min"] is not None else i["max"]
        elif i["min"] > i["max"]:
            i["min"], i["max"] = i["max"], i["min"]
        kinds = {e["kind"] for e in i["evidence"]}
        if i["min"] is None:
            i["source"] = "unknown"
        elif any(e["kind"] == "said" and has_amount(e["quote"]) for e in i["evidence"]):
            i["source"] = "said"
        elif "seen" in kinds:
            i["source"] = "seen"
        elif "caption" in kinds:
            i["source"] = "caption"
        else:  # a number nobody said or showed
            i["source"], i["min"], i["max"] = "unknown", None, None
        i["amount"] = amount_text(i)
        ingredients.append(i)

        own = next((d for d in draft["doubts"] if d["about"].lower() == i["name"].lower()), None)
        wrong = i["source"] == "said" and not agrees(i)
        if i["source"] != "said" or wrong:
            why = {"said": "The amount written down does not match the number she says.",
                   "seen": "Amount guessed from the picture, she never said it.",
                   "caption": "Amount is only in the on-screen text, she never said it.",
                   "unknown": "She never says the amount and it is not clear in the video."}[i["source"]]
            doubt("amount", i["name"], own["why"] if own else why,
                  own["question_hi"] if own else f"{i['name_hi']}: कितनी मात्रा डाली थी?",
                  own["question_en"] if own else f"How much {i['name'].lower()} did you add?",
                  i["evidence"], "" if i["min"] is None else i["amount"])

    for unit, hindi in VESSELS.items():
        used = [i for i in ingredients if i["unit"] == unit and i["min"] is not None]
        if used:
            doubt("vessel", unit, f"Every home's {unit} is a different size. Used for: {', '.join(i['name'] for i in used)}.",
                  f"आपके {hindi} में कितने बड़े चम्मच पानी आता है?" if unit in ("cup", "glass") else
                  f"आपकी {hindi} में कितने बड़े चम्मच पानी आता है?",
                  f"How many tablespoons of water fill your {unit}?", [e for i in used for e in i["evidence"][:1]])

    names = {i["name"].lower() for i in ingredients}
    for d in draft["doubts"]:
        if d["about"].lower() not in names:
            doubt("other", d["about"], d["why"], d["question_hi"], d["question_en"], ok(d["evidence"]), d["our_guess"])

    steps = []
    for n, s in enumerate(draft["steps"], 1):
        s = {"n": n, "text": s["text"], "evidence": ok(s["evidence"]), "safety": s["safety"],
             "done_when": claim(s["done_when"]) if s["done_when"] else None}
        if s["done_when"] and not s["done_when"]["evidence"]:
            s["done_when"] = None  # an invented sign of doneness is worse than none
        if not s["evidence"]:
            doubt("step", f"step {n}", f"We could not find this in the video: {s['text']}",
                  "क्या यह कदम सही है?", "Is this step right?", [], s["text"])
        steps.append(s)
    return {"title": claim(draft["title"]), "ingredients": ingredients, "steps": steps,
            "notes": [c for c in map(claim, draft["notes"]) if c["evidence"]], "ask_dadi": doubts}


def all_evidence(recipe):
    """Every timestamp in the recipe, so each can be given a photo."""
    for c in [recipe["title"], *recipe["notes"], *recipe["ingredients"], *recipe["ask_dadi"], *recipe["steps"]]:
        yield from c["evidence"]
    for s in recipe["steps"]:
        if s["done_when"]:
            yield from s["done_when"]["evidence"]
