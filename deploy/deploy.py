"""Put Andaaz Se on AWS. Run from the project folder.

python deploy/deploy.py key            once: copy the Gemini key from .env to an encrypted parameter
python deploy/deploy.py [sample id]    build the container and update the site. Needs Docker
"""
import base64, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
from andaaz.aws import BUCKET, REGION, client


def save_key():
    client("ssm").put_parameter(Name="/andaaz-se/gemini-key", Type="SecureString", Overwrite=True, Value=os.environ["GEMINI_API_KEY"])
    print("Key saved, encrypted, as /andaaz-se/gemini-key")


def deployer():
    """A role only CloudFormation can use, limited to this app. Needed because CloudFormation cannot borrow an `aws login` session."""
    iam, me = client("iam"), client("sts").get_caller_identity()["Account"]
    here = f"{REGION}:{me}"
    can = [
        ("lambda:*", [f"arn:aws:lambda:{here}:function:andaaz-se", f"arn:aws:lambda:{here}:function:andaaz-se:*"]),
        ("dynamodb:*", [f"arn:aws:dynamodb:{here}:table/andaaz-se-*"]),
        ("logs:*", [f"arn:aws:logs:{here}:log-group:/aws/lambda/andaaz-se*"]),
        ("logs:DescribeLogGroups", ["*"]),
        ("apigateway:*", [f"arn:aws:apigateway:{REGION}::/apis", f"arn:aws:apigateway:{REGION}::/apis/*", f"arn:aws:apigateway:{REGION}::/tags/*"]),
        ("cognito-idp:*", ["*"]),
        (["ecr:GetRepositoryPolicy", "ecr:SetRepositoryPolicy", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:DescribeImages"], [f"arn:aws:ecr:{here}:repository/andaaz-se"]),
        (["iam:GetRole", "iam:CreateRole", "iam:DeleteRole", "iam:UpdateAssumeRolePolicy", "iam:TagRole", "iam:UntagRole", "iam:PassRole",
          "iam:PutRolePolicy", "iam:GetRolePolicy", "iam:DeleteRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies"], [f"arn:aws:iam::{me}:role/andaaz-se-*"]),
    ]
    trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": "cloudformation.amazonaws.com"}, "Action": "sts:AssumeRole",
                                                     "Condition": {"StringEquals": {"aws:SourceAccount": me}}}]}
    try:
        iam.create_role(RoleName="deploy-andaaz-se", AssumeRolePolicyDocument=json.dumps(trust), Description="CloudFormation uses this to deploy Andaaz Se")
        new = True
    except iam.exceptions.EntityAlreadyExistsException:
        new = False
    iam.put_role_policy(RoleName="deploy-andaaz-se", PolicyName="andaaz-se", PolicyDocument=json.dumps(
        {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": a, "Resource": on} for a, on in can]}))
    if new:
        time.sleep(15)  # a new role takes a moment to be usable
    return f"arn:aws:iam::{me}:role/deploy-andaaz-se"


def stack(name, file, role, **values):
    """Create or update one CloudFormation stack and return its outputs."""
    cf = client("cloudformation")
    given = dict(StackName=name, TemplateBody=(ROOT / "deploy" / file).read_text(), Capabilities=["CAPABILITY_IAM"], RoleARN=role,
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


def build(repo):
    """Build the container on this computer and push it to Amazon ECR."""
    image = f"{repo}:{time.strftime('%Y%m%d-%H%M%S')}"
    token = client("ecr").get_authorization_token()["authorizationData"][0]["authorizationToken"]
    user, password = base64.b64decode(token).decode().split(":")
    sh = lambda *cmd, **more: subprocess.run(cmd, check=True, cwd=ROOT, **more)
    sh("docker", "login", "--username", user, "--password-stdin", repo.split("/")[0], input=password.encode(), stdout=subprocess.DEVNULL)
    sh("docker", "build", "--platform", "linux/arm64", "--provenance=false", "-q", "-f", "deploy/Dockerfile", "-t", image, ".")
    print("pushing the container...", flush=True)
    sh("docker", "push", "-q", image)
    return image


def main(sample):
    role, repo = deployer(), repository()
    out = stack("andaaz-se", "template.yaml", role, Image=build(repo), Bucket=BUCKET, Sample=sample)
    client("s3").put_bucket_cors(Bucket=BUCKET, CORSConfiguration={"CORSRules": [
        {"AllowedOrigins": [out["Site"], "http://localhost:8000"], "AllowedMethods": ["POST"], "AllowedHeaders": ["*"], "MaxAgeSeconds": 3000}]})
    client("s3").put_bucket_lifecycle_configuration(Bucket=BUCKET, LifecycleConfiguration={"Rules": [
        {"ID": "unused-uploads", "Status": "Enabled", "Filter": {"Prefix": "uploads/"}, "Expiration": {"Days": 1}}]})
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    save_key() if sys.argv[1:] == ["key"] else main(sys.argv[1] if sys.argv[1:] else os.getenv("SAMPLE", ""))
