"""Amazon S3 keeps the videos and recipes. Amazon Transcribe turns her Hindi into words with times."""
import functools, json, os, time

import boto3
from botocore.config import Config

from .log import log

REGION = os.getenv("AWS_REGION", "ap-southeast-2")
BUCKET = os.getenv("BUCKET", "andaaz-se-454572319774-ap-southeast-2-an")


@functools.cache
def client(service):
    """In Lambda the function's own role is used. On a laptop, the AWS_PROFILE in .env."""
    return boto3.Session(profile_name=os.getenv("AWS_PROFILE") or None, region_name=REGION).client(
        service, endpoint_url=f"https://s3.{REGION}.amazonaws.com" if service == "s3" else None,  # links need the Region's own address
        config=Config(signature_version="s3v4" if service == "s3" else None, connect_timeout=10, read_timeout=40,
                               retries={"max_attempts": 5, "mode": "standard"}))


def save_json(key, value):
    client("s3").put_object(Bucket=BUCKET, Key=key, ContentType="application/json",
                            Body=json.dumps(value, ensure_ascii=False).encode())


def load_json(key):
    """The saved value, or None if there is none."""
    s3 = client("s3")
    try:
        return json.load(s3.get_object(Bucket=BUCKET, Key=key)["Body"])
    except s3.exceptions.NoSuchKey:
        return None


def transcribe(video, job):
    s3, tr = client("s3"), client("transcribe")
    s3.upload_file(str(video), BUCKET, f"videos/{job}.mp4")
    log("video in S3")
    try:
        tr.start_transcription_job(
            TranscriptionJobName=job, LanguageCode="hi-IN", MediaFormat="mp4",
            Media={"MediaFileUri": f"s3://{BUCKET}/videos/{job}.mp4"},
            OutputBucketName=BUCKET, OutputKey=f"transcripts/{job}.json")
    except tr.exceptions.ConflictException:
        log("this video was already sent to Transcribe, reusing that job")
    while True:
        j = tr.get_transcription_job(TranscriptionJobName=job)["TranscriptionJob"]
        if j["TranscriptionJobStatus"] == "FAILED":
            raise RuntimeError("Transcribe: " + j["FailureReason"])
        if j["TranscriptionJobStatus"] == "COMPLETED":
            break
        time.sleep(3)
    data = json.load(s3.get_object(Bucket=BUCKET, Key=f"transcripts/{job}.json")["Body"])
    words = [{"t": float(i["start_time"]), "w": i["alternatives"][0]["content"]}
             for i in data["results"]["items"] if i["type"] == "pronunciation"]
    log(f"Transcribe: {len(words)} words")
    return words
