"""Consumidor de EventBridge: aviso interno por SNS cuando se confirma una inscripción."""
import json
import logging
import os

from common import client

log = logging.getLogger()
log.setLevel(logging.INFO)


# Recibe una inscripción de EventBridge y publica un aviso interno sin datos personales en SNS.
def lambda_handler(event, context):
    detail_type = event.get("detail-type")
    detail = event.get("detail") or {}
    if detail_type != "STUDENT_REGISTERED":
        log.info("Evento ignorado: %s", detail_type)
        return {"published": False}
    # Sin correo ni nombre: solo lo necesario para el aviso interno.
    message = {
        "event": detail_type,
        "workshopId": detail.get("workshopId"),
        "registeredAt": detail.get("registeredAt"),
    }
    # Si SNS falla, la excepción hace que EventBridge reintente según la RetryPolicy de la regla.
    client("sns").publish(
        TopicArn=os.environ["TOPIC_ARN"],
        Subject="Nueva inscripción en un taller",
        Message=json.dumps(message, ensure_ascii=False),
    )
    log.info("Aviso SNS publicado para el taller %s", message["workshopId"])
    return {"published": True}
