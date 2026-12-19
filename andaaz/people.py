"""Who is signed in (Amazon Cognito), and how many videos each person has used today (Amazon DynamoDB)."""
import os, time
from datetime import datetime, timedelta, timezone

from .aws import client

PER_PERSON = int(os.getenv("PER_PERSON", 3))  # videos a day for one person
EVERYONE = int(os.getenv("EVERYONE", 10))     # videos a day in total, so many new accounts cannot use up the credits
INDIA = timezone(timedelta(hours=5, minutes=30))


class LimitReached(Exception):
    pass


def table():
    return os.environ["TABLE"]


def who(token):
    """The person's permanent id, or None. Cognito checks the token, including whether it was revoked."""
    cognito = client("cognito-idp")
    try:
        user = cognito.get_user(AccessToken=token)
    except (cognito.exceptions.NotAuthorizedException, cognito.exceptions.UserNotFoundException, cognito.exceptions.InvalidParameterException):
        return None
    return next(a["Value"] for a in user["UserAttributes"] if a["Name"] == "sub")


def day():
    return "day#" + datetime.now(INDIA).strftime("%Y-%m-%d")


def use_one(person, job):
    """Count one video and remember whose it is, in one step, so two quick clicks cannot pass the limit."""
    def count(who_, most):
        return {"Update": {
            "TableName": table(), "Key": {"who": {"S": who_}, "what": {"S": day()}},
            "UpdateExpression": "ADD used :one SET gone_after = :gone",
            "ConditionExpression": "attribute_not_exists(used) OR used < :most",
            "ExpressionAttributeValues": {":one": {"N": "1"}, ":most": {"N": str(most)}, ":gone": {"N": str(int(time.time()) + 3 * 86400)}}}}
    db = client("dynamodb")
    try:
        db.transact_write_items(TransactItems=[
            count(person, PER_PERSON), count("everyone", EVERYONE),
            {"Put": {"TableName": table(), "Item": {"who": {"S": person}, "what": {"S": "recipe#" + job}, "added": {"N": str(int(time.time()))}}}}])
    except db.exceptions.TransactionCanceledException as e:
        mine, all_, _ = [r["Code"] == "ConditionalCheckFailed" for r in e.response["CancellationReasons"]]
        if mine:
            raise LimitReached(f"You have added {PER_PERSON} videos today. Come back tomorrow.") from None
        if all_:
            raise LimitReached("We have read as many videos as we can today. Please come back tomorrow.") from None
        raise


def claim(person, job):
    """True the first time, False if this video was already started, None if it is not theirs."""
    db = client("dynamodb")
    try:
        db.update_item(TableName=table(), Key={"who": {"S": person}, "what": {"S": "recipe#" + job}},
                       UpdateExpression="SET started = :t", ConditionExpression="attribute_exists(who) AND attribute_not_exists(started)",
                       ExpressionAttributeValues={":t": {"N": str(int(time.time()))}}, ReturnValuesOnConditionCheckFailure="ALL_OLD")
        return True
    except db.exceptions.ConditionalCheckFailedException as e:
        return False if e.response.get("Item") else None


def name_recipe(person, job, title):
    client("dynamodb").update_item(TableName=table(), Key={"who": {"S": person}, "what": {"S": "recipe#" + job}},
                                   UpdateExpression="SET title = :t", ExpressionAttributeValues={":t": {"S": title}})


def mine(person):
    """Their recipes, newest first, and how many videos they have left today. One without a title is not finished."""
    items = client("dynamodb").query(TableName=table(), KeyConditionExpression="who = :w",
                                     ExpressionAttributeValues={":w": {"S": person}})["Items"]
    used = next((int(i["used"]["N"]) for i in items if i["what"]["S"] == day()), 0)
    done = sorted((i for i in items if "started" in i), key=lambda i: -int(i["added"]["N"]))
    return {"left": max(0, PER_PERSON - used), "recipes": [{"id": i["what"]["S"].removeprefix("recipe#"), "title": i.get("title", {}).get("S", "")} for i in done]}
