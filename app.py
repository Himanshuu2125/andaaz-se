"""The website and its API. Runs on a laptop (python app.py) and, unchanged, as one AWS Lambda function.

GET  /                  the site
GET  /api/setup         where to sign in, and which recipe is the sample
GET  /api/recipe/<id>   progress, or the finished recipe with short-lived links to its video and photos
GET  /api/mine          signed in: their recipes and how many videos they have left today
POST /api/upload        signed in: counts one video, and gives a one-time form that puts it straight into S3
POST /api/start         signed in: turns that video into a recipe in the background
"""
import base64, json, mimetypes, os, re, secrets, shutil, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from andaaz import aws, gemini, people, pipeline
from andaaz.log import log

WEB = Path(__file__).parent / "web"
MAX_MB = 300
ID = re.compile(r"[a-z]+-[0-9a-f]{10,16}")
LAMBDA = os.getenv("AWS_LAMBDA_FUNCTION_NAME")


class Refused(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def good_id(job):
    if not ID.fullmatch(str(job)):
        raise Refused(404, "We could not find that recipe.")
    return job


def say(job, stage, **more):
    aws.save_json(f"results/{job}/status.json", {"stage": stage, "at": int(time.time()), **more})


def link(key):
    return aws.client("s3").generate_presigned_url("get_object", Params={"Bucket": aws.BUCKET, "Key": key}, ExpiresIn=3600)


def recipe(job):
    done = aws.load_json(f"results/{good_id(job)}/result.json")
    if not done:
        status = aws.load_json(f"results/{job}/status.json")
        if not status:
            raise Refused(404, "We could not find that recipe.")
        if status["stage"] != "failed" and time.time() - status["at"] > 31 * 60:  # longer than the job is allowed to run
            return {"stage": "failed", "why": "It took too long."}
        return status
    return {"stage": "done", **done, "video": link(f"videos/{job}.mp4"),
            "photos": {p: link(f"results/{job}/{p}") for p in done["photos"]}}


def setup():
    return {"signin": os.getenv("SIGNIN", ""), "client": os.getenv("SIGNIN_CLIENT", ""), "sample": os.getenv("SAMPLE", "")}


def upload(person, body):
    try:
        gemini.key()
    except Exception as e:  # say so now, not after they have sent a whole video
        log(f"no Gemini key: {type(e).__name__}")
        raise Refused(503, "We cannot write recipes right now. Please try again later.") from None
    job = "web-" + secrets.token_hex(8)
    try:
        people.use_one(person, job)
    except people.LimitReached as e:
        raise Refused(429, str(e)) from None
    form = aws.client("s3").generate_presigned_post(
        aws.BUCKET, f"uploads/{job}", ExpiresIn=900, Conditions=[["content-length-range", 1, MAX_MB * 1024 * 1024]])
    return {"id": job, "url": form["url"], "fields": form["fields"]}


def start(person, body):
    job = good_id(body.get("id"))
    first = people.claim(person, job)
    if first is None:
        raise Refused(404, "We could not find that video.")
    if not first:
        return {"id": job}  # a second click must not run it twice
    say(job, "prepare")
    if LAMBDA:
        try:
            aws.client("lambda").invoke(FunctionName=LAMBDA, InvocationType="Event", Payload=json.dumps({"job": job, "person": person}))
        except Exception:
            say(job, "failed")
            raise
    else:
        threading.Thread(target=work, args=(job, person), daemon=True).start()
    return {"id": job}


def work(job, person):
    s3 = aws.client("s3")
    try:
        with tempfile.TemporaryDirectory() as d:
            s3.download_file(aws.BUCKET, f"uploads/{job}", f"{d}/video")
            done = pipeline.main(f"{d}/video", job, lambda stage: say(job, stage))
        people.name_recipe(person, job, done["recipe"]["title"]["text"])
        s3.delete_object(Bucket=aws.BUCKET, Key=f"uploads/{job}")  # the converted copy in videos/ is the one we keep
    except pipeline.CannotRead as e:
        say(job, "failed", why=str(e))
    except Exception as e:
        log(f"{job} failed: {type(e).__name__}: {e}")
        say(job, "failed")
    finally:
        if LAMBDA:  # the next run may reuse this machine, so leave no family video on it
            shutil.rmtree(pipeline.RESULTS / job, ignore_errors=True)


def page(path):
    file = (WEB / ("index.html" if path == "/" else path.lstrip("/"))).resolve()
    if WEB not in file.parents or not file.is_file():
        raise Refused(404, "Nothing here.")
    return file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream"


def signed_in(token):
    person = people.who(token.removeprefix("Bearer ")) if token else None
    if not person:
        raise Refused(401, "Please sign in first.")
    return person


def answer(method, path, raw, token=""):
    """One request in, (status, type, bytes) out."""
    try:
        if method == "GET" and not path.startswith("/api/"):
            data, kind = page(path)
            return 200, kind, data
        if method == "GET" and path.startswith("/api/recipe/"):
            out = recipe(path.removeprefix("/api/recipe/"))
        elif method == "GET" and path == "/api/setup":
            out = setup()
        elif method == "GET" and path == "/api/mine":
            out = people.mine(signed_in(token))
        elif method == "POST" and path in ("/api/upload", "/api/start"):
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                body = None
            if not isinstance(body, dict):
                raise Refused(400, "We could not read that request.")
            out = (upload if path == "/api/upload" else start)(signed_in(token), body)
        else:
            raise Refused(404, "Nothing here.")
        return 200, "application/json", json.dumps(out, ensure_ascii=False).encode()
    except Refused as e:
        return e.code, "application/json", json.dumps({"error": e.message}).encode()
    except Exception as e:
        log(f"{method} {path} failed: {type(e).__name__}: {e}")
        return 500, "application/json", json.dumps({"error": "Something went wrong on our side. Please try again."}).encode()


HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
           "Strict-Transport-Security": "max-age=31536000",
           "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
           "img-src 'self' data: https://*.amazonaws.com; media-src https://*.amazonaws.com; "
           "connect-src 'self' https://*.amazonaws.com https://*.amazoncognito.com; frame-ancestors 'none'; base-uri 'none'"}


def handler(event, _context):
    """AWS Lambda: either a web request, or the long job that start() handed over."""
    if "job" in event:
        return work(event["job"], event["person"])
    raw = event.get("body") or ""
    raw = base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode()
    code, kind, data = answer(event["requestContext"]["http"]["method"], event["rawPath"], raw, event.get("headers", {}).get("authorization", ""))
    return {"statusCode": code, "headers": {"Content-Type": kind, **HEADERS}, "isBase64Encoded": True,
            "body": base64.b64encode(data).decode()}


class Laptop(BaseHTTPRequestHandler):
    def reply(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > 10_000:
            return self.send_error(413)
        code, kind, data = answer(self.command, self.path.split("?")[0], self.rfile.read(size), self.headers.get("Authorization", ""))
        self.send_response(code)
        for k, v in {"Content-Type": kind, "Content-Length": str(len(data)), "Cache-Control": "no-store", **HEADERS}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)
    do_GET = do_POST = reply

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    print("Andaaz Se is on http://localhost:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Laptop).serve_forever()
