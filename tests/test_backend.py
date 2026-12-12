"""Pruebas locales con moto (AWS simulado). Ejecutar: python -m pytest -q tests"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest import mock

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
import app  # noqa: E402
import common  # noqa: E402
import notify  # noqa: E402
import reminder  # noqa: E402

ADMIN = {"sub": "admin-sub", "cognito:groups": "admin"}
STUDENT = {"sub": "student-sub", "email": "e@uni.edu", "email_verified": "true"}


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def body(start=None, capacity=2):
    start = start or datetime.now(timezone.utc) + timedelta(days=5)
    return {"name": "Introducción a AWS", "description": "Práctica", "category": "Tecnología",
            "location": "Aula 3", "startAt": iso(start), "endAt": iso(start + timedelta(hours=2)),
            "capacity": capacity}


def ev(method, resource, claims=None, data=None, wid=None, qs=None):
    return {"httpMethod": method, "resource": resource,
            "pathParameters": {"id": wid} if wid else None, "queryStringParameters": qs,
            "body": json.dumps(data) if data is not None else None,
            "requestContext": {"authorizer": {"claims": claims}} if claims else {}}


@pytest.fixture
def aws():
    env = {"AWS_DEFAULT_REGION": "us-east-1", "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x",
           "TABLE_NAME": "workshops-dev-workshops", "EVENT_BUS_NAME": "bus",
           "SCHEDULE_GROUP_NAME": "workshops-dev-reminders", "TOPIC_ARN": "",
           "REMINDER_FUNCTION_ARN": "arn:aws:lambda:us-east-1:123456789012:function:r",
           "SCHEDULER_ROLE_ARN": "arn:aws:iam::123456789012:role/s", "SENDER_EMAIL": "no-reply@uni.edu"}
    with mock.patch.dict(os.environ, env), mock_aws():
        common._clients.clear()
        ddb = boto3.client("dynamodb")
        ddb.create_table(
            TableName=env["TABLE_NAME"], BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in ("PK", "SK", "GSI1PK", "GSI1SK")],
            KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
            GlobalSecondaryIndexes=[{"IndexName": "GSI1", "Projection": {"ProjectionType": "ALL"},
                                     "KeySchema": [{"AttributeName": "GSI1PK", "KeyType": "HASH"},
                                                   {"AttributeName": "GSI1SK", "KeyType": "RANGE"}]}])
        boto3.client("events").create_event_bus(Name="bus")
        boto3.client("scheduler").create_schedule_group(Name=env["SCHEDULE_GROUP_NAME"])
        yield
        common._clients.clear()


def create(data=None):
    r = app.lambda_handler(ev("POST", "/api/workshops", ADMIN, data or body()), None)
    assert r["statusCode"] == 201, r
    return json.loads(r["body"])


def test_healthz_and_public_catalog_pagination(aws):
    assert json.loads(app.lambda_handler(ev("GET", "/api/healthz"), None)["body"]) == {"status": "ok"}
    base = datetime.now(timezone.utc) + timedelta(days=3)
    for i in range(3):
        create(body(base + timedelta(days=i)))
    r = app.lambda_handler(ev("GET", "/api/workshops", qs={"limit": "2"}), None)
    page = json.loads(r["body"])
    assert r["headers"]["Content-Type"] == "application/json"
    assert len(page["items"]) == 2 and page["nextCursor"]
    assert page["items"][0]["startAt"] < page["items"][1]["startAt"]
    assert "PK" not in page["items"][0]
    page2 = json.loads(app.lambda_handler(
        ev("GET", "/api/workshops", qs={"limit": "2", "cursor": page["nextCursor"]}), None)["body"])
    assert len(page2["items"]) == 1
    bad = app.lambda_handler(ev("GET", "/api/workshops", qs={"cursor": "basura"}), None)
    assert bad["statusCode"] == 400 and bad["headers"]["Content-Type"] == "application/problem+json"
    assert app.lambda_handler(ev("GET", "/api/workshops/{id}", wid="nope"), None)["statusCode"] == 404


def test_admin_role_enforced_by_api(aws):
    assert app.lambda_handler(ev("POST", "/api/workshops", None, body()), None)["statusCode"] == 401
    assert app.lambda_handler(ev("POST", "/api/workshops", STUDENT, body()), None)["statusCode"] == 403
    multi = {"sub": "x", "cognito:groups": "[teachers admin]"}
    assert app.lambda_handler(ev("POST", "/api/workshops", multi, body()), None)["statusCode"] == 201
    w = create()
    assert app.lambda_handler(ev("DELETE", "/api/workshops/{id}", STUDENT, wid=w["id"]), None)["statusCode"] == 403
    bad = body(); bad["capacity"] = 0
    assert app.lambda_handler(ev("POST", "/api/workshops", ADMIN, bad), None)["statusCode"] == 400


def test_registration_duplicate_full_cancelled(aws):
    w = create(body(capacity=1))
    r = app.lambda_handler(ev("POST", "/api/workshops/{id}/register", STUDENT, wid=w["id"]), None)
    assert r["statusCode"] == 201 and json.loads(r["body"])["status"] == "confirmed"
    dup = app.lambda_handler(ev("POST", "/api/workshops/{id}/register", STUDENT, wid=w["id"]), None)
    assert dup["statusCode"] == 409 and json.loads(dup["body"])["code"] == "ALREADY_REGISTERED"
    full = app.lambda_handler(ev("POST", "/api/workshops/{id}/register", {"sub": "otro"}, wid=w["id"]), None)
    assert json.loads(full["body"])["code"] == "FULL"
    got = json.loads(app.lambda_handler(ev("GET", "/api/workshops/{id}", wid=w["id"]), None)["body"])
    assert got["registeredCount"] == 1
    assert app.lambda_handler(ev("DELETE", "/api/workshops/{id}", ADMIN, wid=w["id"]), None)["statusCode"] == 204
    c = app.lambda_handler(ev("POST", "/api/workshops/{id}/register", {"sub": "z"}, wid=w["id"]), None)
    assert json.loads(c["body"])["code"] == "CANCELLED"
    got = json.loads(app.lambda_handler(ev("GET", "/api/workshops/{id}", wid=w["id"]), None)["body"])
    assert got["status"] == "cancelled"


def test_concurrent_registrations_do_not_exceed_capacity(aws):
    w = create(body(capacity=3))
    def go(i):
        return app.lambda_handler(ev("POST", "/api/workshops/{id}/register", {"sub": f"u{i % 5}"}, wid=w["id"]), None)["statusCode"]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(go, range(20)))
    assert codes.count(201) == 3
    got = json.loads(app.lambda_handler(ev("GET", "/api/workshops/{id}", wid=w["id"]), None)["body"])
    assert got["registeredCount"] == 3


def test_schedule_lifecycle(aws):
    sch = boto3.client("scheduler")
    w = create()
    s = sch.get_schedule(Name=f"reminder-{w['id']}", GroupName="workshops-dev-reminders")
    run_at = datetime.strptime(w["startAt"], "%Y-%m-%dT%H:%M:%SZ") - timedelta(hours=24)
    assert s["ScheduleExpression"] == f"at({run_at:%Y-%m-%dT%H:%M:%S})"
    new = body(datetime.now(timezone.utc) + timedelta(days=9))
    assert app.lambda_handler(ev("PUT", "/api/workshops/{id}", ADMIN, new, wid=w["id"]), None)["statusCode"] == 200
    s = sch.get_schedule(Name=f"reminder-{w['id']}", GroupName="workshops-dev-reminders")
    assert json.loads(s["Target"]["Input"])["startAt"] == new["startAt"]
    app.lambda_handler(ev("DELETE", "/api/workshops/{id}", ADMIN, wid=w["id"]), None)
    with pytest.raises(Exception):
        sch.get_schedule(Name=f"reminder-{w['id']}", GroupName="workshops-dev-reminders")


def test_too_late_reminder_keeps_workshop(aws):
    w = create(body(datetime.now(timezone.utc) + timedelta(hours=3)))
    item = common.table().get_item(Key={"PK": f"WORKSHOP#{w['id']}", "SK": "META"})["Item"]
    assert item["reminderStatus"] == "too_late" and item["status"] == "scheduled"


def test_capacity_cannot_drop_below_registered(aws):
    w = create(body(capacity=2))
    for s in ("a", "b"):
        app.lambda_handler(ev("POST", "/api/workshops/{id}/register", {"sub": s}, wid=w["id"]), None)
    b = body(capacity=1); b["startAt"], b["endAt"] = w["startAt"], w["endAt"]
    assert app.lambda_handler(ev("PUT", "/api/workshops/{id}", ADMIN, b, wid=w["id"]), None)["statusCode"] == 409


def test_reminder_sends_once_and_skips_stale(aws):
    w = create(body(capacity=5))
    for s in ("a", "b", "c"):
        app.lambda_handler(ev("POST", "/api/workshops/{id}/register", {"sub": s}, wid=w["id"]), None)
    emails = {"a": "a@uni.edu", "b": "b@uni.edu", "c": None}
    sent = []
    with mock.patch.object(reminder, "verified_email", side_effect=lambda s: emails[s]), \
         mock.patch.object(reminder, "send_email", side_effect=lambda to, _w: sent.append(to)):
        r1 = reminder.lambda_handler({"workshopId": w["id"], "startAt": w["startAt"]}, None)
        r2 = reminder.lambda_handler({"workshopId": w["id"], "startAt": w["startAt"]}, None)
        stale = reminder.lambda_handler({"workshopId": w["id"], "startAt": "2030-01-01T00:00:00Z"}, None)
    assert r1["sent"] == 2 and r1["noVerifiedEmail"] == 1
    assert r2["sent"] == 0 and r2["alreadyProcessed"] == 3
    assert sorted(sent) == ["a@uni.edu", "b@uni.edu"]
    assert stale["skipped"] == "stale"


def test_reminder_retries_only_failed(aws):
    w = create(body(capacity=5))
    for s in ("a", "b"):
        app.lambda_handler(ev("POST", "/api/workshops/{id}/register", {"sub": s}, wid=w["id"]), None)
    from botocore.exceptions import ClientError
    calls = []
    def flaky(to, _w):
        calls.append(to)
        if to == "b@x" and calls.count("b@x") == 1:
            raise ClientError({"Error": {"Code": "Throttling"}}, "SendEmail")
    with mock.patch.object(reminder, "verified_email", side_effect=lambda s: f"{s}@x"), \
         mock.patch.object(reminder, "send_email", side_effect=flaky):
        with pytest.raises(RuntimeError):
            reminder.lambda_handler({"workshopId": w["id"], "startAt": w["startAt"]}, None)
        r = reminder.lambda_handler({"workshopId": w["id"], "startAt": w["startAt"]}, None)
    assert r["sent"] == 1 and calls == ["a@x", "b@x", "b@x"]


def test_reminder_skips_cancelled(aws):
    w = create()
    app.lambda_handler(ev("DELETE", "/api/workshops/{id}", ADMIN, wid=w["id"]), None)
    assert reminder.lambda_handler({"workshopId": w["id"], "startAt": w["startAt"]}, None)["skipped"] == "not_active"


def test_notify_publishes_without_pii(aws):
    sns = boto3.client("sns")
    arn = sns.create_topic(Name="t")["TopicArn"]
    pub = mock.Mock()
    with mock.patch.dict(os.environ, {"TOPIC_ARN": arn}), mock.patch.object(notify, "client", return_value=pub):
        notify.lambda_handler({"detail-type": "STUDENT_REGISTERED",
                               "detail": {"workshopId": "w1", "studentId": "s", "registeredAt": "t"}}, None)
    msg = json.loads(pub.publish.call_args.kwargs["Message"])
    assert msg["workshopId"] == "w1" and "studentId" not in msg
