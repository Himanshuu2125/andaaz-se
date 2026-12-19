"""Put Andaaz Se on AWS. Run from the project folder.

python deploy/deploy.py key            once: copy the Gemini key from .env to an encrypted parameter
python deploy/deploy.py [sample id]    build the container in AWS and update the site
"""
import io, json, os, sys, time, zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
from andaaz.aws import BUCKET, client


def save_key():
    client("ssm").put_parameter(Name="/andaaz-se/gemini-key", Type="SecureString", Overwrite=True, Value=os.environ["GEMINI_API_KEY"])
    print("Key saved, encrypted, as /andaaz-se/gemini-key")


def stack(name, file, **values):
    """Create or update one CloudFormation stack and return its outputs."""
    cf = client("cloudformation")
    given = dict(StackName=name, TemplateBody=(ROOT / "deploy" / file).read_text(), Capabilities=["CAPABILITY_IAM"],
                 Parameters=[{"ParameterKey": k, "ParameterValue": v} for k, v in values.items()])
    try:
        cf.create_stack(**given, OnFailure="DELETE")
        done = "stack_create_complete"
    except cf.exceptions.AlreadyExistsException:
        done = "stack_update_complete"
        try:
            cf.update_stack(**given)
        except cf.exceptions.ClientError as e:
            if "No updates" not in str(e):
                raise
            done = None
    if done:
        print(f"{name}: working...", flush=True)
        cf.get_waiter(done).wait(StackName=name, WaiterConfig={"Delay": 10, "MaxAttempts": 90})
    return {o["OutputKey"]: o["OutputValue"] for o in cf.describe_stacks(StackName=name)["Stacks"][0].get("Outputs", [])}


def repository():
    """Made here and not in the template: CloudFormation could not create it with an `aws login` session."""
    ecr = client("ecr")
    try:
        return ecr.create_repository(repositoryName="andaaz-se", imageScanningConfiguration={"scanOnPush": True})["repository"]["repositoryUri"]
    except ecr.exceptions.RepositoryAlreadyExistsException:
        return ecr.describe_repositories(repositoryNames=["andaaz-se"])["repositories"][0]["repositoryUri"]


def build():
    """Send only the app's own files to CodeBuild, and wait for the container."""
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        for f in [ROOT / "app.py", ROOT / "requirements.txt", ROOT / ".dockerignore", ROOT / "deploy/Dockerfile", *(ROOT / "andaaz").glob("*.py"), *(ROOT / "web").glob("*")]:
            z.write(f, f.relative_to(ROOT))
    client("s3").put_object(Bucket=BUCKET, Key="deploy/source.zip", Body=data.getvalue())
    tag, cb = time.strftime("%Y%m%d-%H%M%S"), client("codebuild")
    job = cb.start_build(projectName="andaaz-se", environmentVariablesOverride=[{"name": "TAG", "value": tag}])["build"]["id"]
    print("building the container in AWS...", flush=True)
    while (b := cb.batch_get_builds(ids=[job])["builds"][0])["buildStatus"] == "IN_PROGRESS":
        time.sleep(10)
    if b["buildStatus"] != "SUCCEEDED":
        sys.exit(f"Build {b['buildStatus']}. Log: {b.get('logs', {}).get('deepLink')}")
    return tag


def main(sample):
    repo = repository()
    stack("andaaz-se-build", "build.yaml", Bucket=BUCKET, Repo=repo)
    out = stack("andaaz-se", "template.yaml", Image=f"{repo}:{build()}", Bucket=BUCKET, Sample=sample)
    client("s3").put_bucket_cors(Bucket=BUCKET, CORSConfiguration={"CORSRules": [
        {"AllowedOrigins": [out["Site"], "http://localhost:8000"], "AllowedMethods": ["POST"], "AllowedHeaders": ["*"], "MaxAgeSeconds": 3000}]})
    client("s3").put_bucket_lifecycle_configuration(Bucket=BUCKET, LifecycleConfiguration={"Rules": [
        {"ID": "unused-uploads", "Status": "Enabled", "Filter": {"Prefix": "uploads/"}, "Expiration": {"Days": 1}}]})
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    save_key() if sys.argv[1:] == ["key"] else main(sys.argv[1] if sys.argv[1:] else os.getenv("SAMPLE", ""))
