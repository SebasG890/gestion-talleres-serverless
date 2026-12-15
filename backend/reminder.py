"""Recordatorio por correo 24 h antes de startAt.

EventBridge Scheduler invoca esta Lambda con {"workshopId": ..., "startAt": ...}.
Para la demo en dev se puede invocar a mano con el mismo cuerpo (ver docs/GUIA_FEDORA.md).
"""
import logging
import os

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from common import client, parse_iso, table, workshop_pk

log = logging.getLogger()
log.setLevel(logging.INFO)


def verified_email(sub):
    """Busca en Cognito el correo del usuario por su sub; solo lo usa si está verificado."""
    resp = client("cognito-idp").list_users(
        UserPoolId=os.environ["USER_POOL_ID"], Filter=f'sub = "{sub}"', Limit=1)
    users = resp.get("Users", [])
    if not users or not users[0].get("Enabled", True):
        return None
    attrs = {a["Name"]: a["Value"] for a in users[0].get("Attributes", [])}
    if attrs.get("email_verified") != "true":
        return None
    return attrs.get("email")


# Prepara el texto del recordatorio y solicita su envío mediante Amazon SES.
def send_email(to, workshop):
    start = parse_iso(workshop["startAt"]).strftime("%d/%m/%Y a las %H:%M UTC")
    text = (f"Hola:\n\nTe recordamos que mañana tienes el taller «{workshop['name']}».\n"
            f"Fecha: {start}\nLugar: {workshop['location']}\n\n"
            "Si no puedes asistir, avisa a la organización.\n")
    client("sesv2").send_email(
        FromEmailAddress=os.environ["SENDER_EMAIL"],
        Destination={"ToAddresses": [to]},
        Content={"Simple": {
            "Subject": {"Data": f"Recordatorio: {workshop['name']}", "Charset": "UTF-8"},
            "Body": {"Text": {"Data": text, "Charset": "UTF-8"}}}})


def claim(key, start_at):
    """Marca la inscripción como procesada para este startAt. False si ya lo estaba."""
    try:
        table().update_item(
            Key=key, UpdateExpression="SET reminderSentFor = :s",
            ConditionExpression="attribute_exists(PK) AND (attribute_not_exists(reminderSentFor) OR reminderSentFor <> :s)",
            ExpressionAttributeValues={":s": start_at})
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


# Quita la marca del recordatorio fallido para permitir otro intento de envío.
def release(key, start_at):
    table().update_item(Key=key, UpdateExpression="REMOVE reminderSentFor",
                        ConditionExpression="reminderSentFor = :s",
                        ExpressionAttributeValues={":s": start_at})


# Procesa el aviso programado y envía recordatorios a inscritos con correo verificado.
def lambda_handler(event, context):
    workshop_id, start_at = event.get("workshopId"), event.get("startAt")
    if not workshop_id or not start_at:
        log.error("Evento sin workshopId o startAt")
        return {"sent": 0, "skipped": "invalid_event"}

    t = table()
    pk = workshop_pk(workshop_id)
    workshop = t.get_item(Key={"PK": pk, "SK": "META"}, ConsistentRead=True).get("Item")
    if not workshop or workshop.get("status") != "scheduled":
        log.info("Taller %s inexistente o cancelado: no se envía.", workshop_id)
        return {"sent": 0, "skipped": "not_active"}
    if workshop.get("startAt") != start_at:
        log.info("Taller %s reprogramado (%s != %s): recordatorio obsoleto.",
                 workshop_id, workshop.get("startAt"), start_at)
        return {"sent": 0, "skipped": "stale"}

    sent = already = no_email = failed = 0
    kwargs = {"KeyConditionExpression": Key("PK").eq(pk) & Key("SK").begins_with("REG#USER#")}
    while True:
        page = t.query(**kwargs)
        for reg in page.get("Items", []):
            key = {"PK": reg["PK"], "SK": reg["SK"]}
            if reg.get("reminderSentFor") == start_at or not claim(key, start_at):
                already += 1
                continue
            email = verified_email(reg["userId"])
            if not email:
                no_email += 1  # queda marcado: reintentar no lo arreglaría
                log.warning("Inscripción sin correo verificado en el taller %s", workshop_id)
                continue
            try:
                send_email(email, workshop)
                sent += 1
            except ClientError:
                log.exception("Fallo SES en el taller %s", workshop_id)
                release(key, start_at)  # se podrá reintentar
                failed += 1
        if "LastEvaluatedKey" not in page:
            break
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    summary = {"sent": sent, "alreadyProcessed": already, "noVerifiedEmail": no_email, "failed": failed}
    log.info("Recordatorio %s: %s", workshop_id, summary)
    if failed:
        # Provoca el reintento asíncrono de Lambda; los ya enviados se saltan.
        raise RuntimeError(f"{failed} envíos fallidos en el taller {workshop_id}")
    return summary
