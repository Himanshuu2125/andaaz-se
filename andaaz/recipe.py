"""Recipe format, and the plain-code checks that keep it honest.

The model writes a Draft. finish() then checks every claim against the video's transcript and
close looks, gives it a real timestamp, and puts everything doubtful in recipe["ask_dadi"].
"""
import re, unicodedata
from difflib import SequenceMatcher
from typing import Literal, Optional, get_args

from pydantic import BaseModel, Field

Unit = Literal["tsp", "tbsp", "cup", "katori", "glass", "ladle", "handful", "pinch", "g", "kg", "ml", "litre", "piece", "none"]
VESSELS = {"cup": "कप", "katori": "कटोरी", "glass": "गिलास", "ladle": "कड़छी"}  # size differs in every home
NUMBERS = {"पाव": .25, "आधा": .5, "आधी": .5, "आधे": .5, "हाफ": .5, "पौन": .75, "पौना": .75, "एक": 1, "वन": 1, "डेढ": 1.5, "दो": 2, "टू": 2, "ढाई": 2.5,
           "तीन": 3, "थ्री": 3, "चार": 4, "फोर": 4, "पाच": 5, "पाँच": 5, "पांच": 5, "फाइव": 5, "छह": 6, "छः": 6, "छ": 6, "छे": 6, "सात": 7, "आठ": 8, "नौ": 9,
           "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13, "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18, "उन्नीस": 19,
           "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90}
MORE = {"साढे": .5, "सवा": .25, "पौने": -.25}  # साढ़े तीन is 3.5, सवा दो is 2.25, पौने दो is 1.75
TIMES = {"सौ": 100, "हजार": 1000}
UNITS = {"कप": "cup", "चम्मच": "spoon", "चमच": "spoon", "कटोरी": "katori", "गिलास": "glass", "किलो": "kg", "ग्राम": "g", "लीटर": "litre", "मुट्ठी": "handful",
         "चुटकी": "pinch", "कडछी": "ladle", "cup": "cup", "cups": "cup", "tsp": "spoon", "tbsp": "spoon", "kg": "kg", "g": "g", "gm": "g", "ml": "ml", "litre": "litre",
         **dict.fromkeys("मिनट घंटा घंटे घंटों सेकंड डिग्री सीटी बार मिनिट दिन".split(), "not an amount")}
BETWEEN = {"बडा", "बडे", "बडी", "छोटा", "छोटे", "छोटी", "भर", "से", "या", "टी", "टेबल"}  # may stand between a number and its unit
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


def amounts(text):
    """Every number in a phrase with its unit: "एक हज़ार पाँच सौ ग्राम" is [(1500, "g")]. The unit is None if none follows."""
    ws = re.sub(r"(?<=\d),(?=\d)", "", plain(text)).replace("-", " ").lower().split()
    out, run, more = [], [], 0

    def flush(unit):
        out.extend((n, unit) for n in run)
        run.clear()
    for w in ws:
        digits = re.fullmatch(r"(\d+(?:\.\d+)?)(\D*)", w)
        half = re.fullmatch(r"(\d+)/(\d+)", w)
        if w in MORE:
            more = MORE[w]
        elif w in NUMBERS or digits or (half and int(half[2])):
            run.append((NUMBERS[w] if w in NUMBERS else float(digits[1]) if digits else int(half[1]) / int(half[2])) + more)
            more = 0
            if digits and digits[2]:
                flush(UNITS.get(digits[2]))
        elif w in TIMES:
            run.append((run.pop() if run else 1 + more) * TIMES[w])
            more = 0
            if len(run) > 1 and run[-2] >= 1000 > run[-1]:  # एक हज़ार + पाँच सौ
                run.append(run.pop() + run.pop())
        elif run and w not in BETWEEN:
            flush(UNITS.get(w))
    flush(None)
    return out


def numbers(text):
    """The numbers in a phrase. A bare एक is left out, because it also means "a"."""
    return [n for n, unit in amounts(text) if unit or n != 1]


def has_amount(quote):
    return any(unit != "not an amount" for _, unit in amounts(quote))


def agrees(i):
    """Do her quotes contain this amount, both ends of it and in this unit? 1500 g and 1.5 kg both count."""
    heard = [a for e in i["evidence"] if e["kind"] == "said" for a in amounts(e["quote"])]
    mine = "spoon" if i["unit"] in ("tsp", "tbsp") else i["unit"]
    scale = {("kg", "g"): 1000, ("g", "kg"): .001, ("litre", "ml"): 1000, ("ml", "litre"): .001}

    def said(x):
        for n, unit in heard:
            same = unit is None or unit == mine or (mine in ("none", "piece") and unit != "not an amount")
            if abs(x * (1 if same else scale.get((mine, unit), 0)) - n) < .01:
                return True
        return False
    return said(i["min"]) and said(i["max"])


def her_unit(i):
    """The AI sometimes tidies "one kilo of milk" into 1 litre. Same number, other unit: use the unit she said."""
    units = {unit for e in i["evidence"] if e["kind"] == "said" for n, unit in amounts(e["quote"]) if n in (i["min"], i["max"])}
    if len(units) == 1 and (unit := units.pop()) in get_args(Unit):
        return {**i, "unit": unit}
    return i


def seconds(stamp):
    m, s = str(stamp).split(":")[-2:]
    return int(m) * 60 + float(s)


def stamp(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


# ---------- checking a claim ----------
def find_quote(quote, about, words, relisten):
    """Real time at which she said this, or None if she did not."""
    q, need = plain(quote).split(), set(numbers(quote))
    no = lambda ws: sum(w in ("नहीं", "नही", "मत", "बिना") for w in ws)  # "do not add salt" is not "add salt"
    if not q:
        return None
    text, best = " ".join(q), (0.0, None)

    def consider(ws, time_at):
        nonlocal best
        for n in {max(1, len(q) - 1), len(q), len(q) + 1}:
            for i in range(max(1, len(ws) - n + 1)):
                near = ws[max(0, i - 1):i + n + 1]
                if not need <= set(numbers(" ".join(near))) or no(near) != no(q):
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


def check(evidence, words, relisten, looked, captions=()):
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
        elif not any(plain(e["quote"]).lower() and plain(e["quote"]).lower() in plain(c).lower() for c in captions):
            t = None  # nobody saw this caption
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


def checker(words, relisten, closeups, moments):
    looked = [seconds(c["time"]) for c in closeups] + [seconds(m["t"]) for m in moments]
    captions = [m.get("caption_amount", "") for m in moments] + [c.get("conflict", "") for c in closeups]
    return lambda evidence: check(evidence, words, relisten, looked, captions)


def kept(draft, *facts):
    """Share of the draft's evidence that the code could prove. Used to choose between two drafts."""
    ok = checker(*facts)
    lists = [x["evidence"] for x in [draft["title"], *draft["ingredients"], *draft["steps"], *draft["notes"], *draft["doubts"]]]
    total = sum(map(len, lists))
    return sum(len(ok(e)) for e in lists) / total if total else 0


def finish(draft, words, relisten, closeups, moments):
    """Draft -> recipe where everything has a checked timestamp and every doubt is in ask_dadi."""
    ok = checker(words, relisten, closeups, moments)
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
        if i["source"] == "said" and not agrees(i):
            i = her_unit(i)
        wrong = i["source"] == "said" and not agrees(i)
        if wrong:  # better no amount than one she did not say
            i["source"], i["min"], i["max"] = "unknown", None, None
        i["amount"] = amount_text(i)
        ingredients.append(i)

        own = next((d for d in draft["doubts"] if d["about"].lower() == i["name"].lower()), None)
        if i["source"] != "said":
            why = {"seen": "Amount guessed from the picture, she never said it.",
                   "caption": "Amount is only in the on-screen text, she never said it.",
                   "unknown": "We heard a number but could not be sure it belongs here." if wrong else "She never says the amount and it is not clear in the video."}[i["source"]]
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
