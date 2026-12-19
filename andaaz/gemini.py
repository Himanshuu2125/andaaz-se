"""Calls to the Gemini API, which watches the video. Bedrock is not open on this AWS project."""
import base64, functools, json, os, re, time, urllib.error, urllib.request
from pathlib import Path

from pydantic import TypeAdapter

from .aws import client
from .log import log

FAST, DEEP = "gemini-3.5-flash-lite", "gemini-helium"
MODELS = (DEEP, "gemini-3.8-flash", "gemini-3.5-flash", FAST)  # best first; the next steps in when a free limit runs out


@functools.cache
def key():
    """From .env on a laptop, from an encrypted Systems Manager parameter in Lambda."""
    if os.getenv("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    return client("ssm").get_parameter(Name=os.environ["GEMINI_KEY_PARAM"], WithDecryption=True)["Parameter"]["Value"]


def b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


class Busy(Exception):
    """The model is overloaded right now, so it is worth asking again."""


def ask(model, parts, shape, tries=3):
    """Ask Gemini and get back data in the given pydantic shape."""
    shape = TypeAdapter(shape)
    body = json.dumps({"model": model, "input": parts, "response_format": {
        "type": "text", "mime_type": "application/json", "schema": shape.json_schema()}}).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/interactions", body,
        {"x-goog-api-key": key(), "Content-Type": "application/json"})
    for n in range(tries):
        try:
            out = json.load(urllib.request.urlopen(req, timeout=90))
            use = out.get("usage", {})
            log(f"tokens {model}: {use.get('total_input_tokens', 0)} in, {use.get('total_output_tokens', 0) + use.get('total_thought_tokens', 0)} out")
            text = "".join(c.get("text", "") for s in out["steps"] if s["type"] == "model_output" for c in s["content"])
            return shape.dump_python(shape.validate_json(re.search(r"[\[{].*[\]}]", text, re.S).group(0)))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503) or n == tries - 1:
                raise (RuntimeError if e.code == 429 else Busy)(f"Gemini {e.code}: {e.read().decode()[:300]}") from None
            time.sleep(8 * (n + 1))
        except (AttributeError, ValueError):
            if n == tries - 1:
                raise


def best(parts, shape, waits=(0, 15, 30)):
    """Ask the best model that answers. Returns (model, answer).

    A busy model is asked again after a short wait, because the fast model misjudges amounts.
    A model whose free limit is used up is skipped."""
    good = list(MODELS[:-1])
    for wait in waits:
        if good:
            time.sleep(wait)
        for model in list(good):
            try:
                return model, ask(model, parts, shape, tries=1)
            except Busy:
                log(f"{model} is busy")
            except Exception as e:
                log(f"{model} not available ({str(e)[:300]})")
                good.remove(model)
    return FAST, ask(FAST, parts, shape)
