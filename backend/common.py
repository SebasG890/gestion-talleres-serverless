"""Utilidades compartidas por los handlers (respuestas, claves y clientes AWS)."""
import json
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3

_clients = {}


def client(name):
    """Crea el cliente una sola vez por contenedor Lambda (y permite simularlo en pruebas)."""
    if name not in _clients:
        _clients[name] = boto3.client(name)
    return _clients[name]


def table():
    if "table" not in _clients:
        _clients["table"] = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _clients["table"]


def workshop_pk(workshop_id):
    return f"WORKSHOP#{workshop_id}"


def registration_sk(sub):
    return f"REG#USER#{sub}"


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def to_json(value):
    """DynamoDB devuelve números como Decimal; los convertimos a int/float."""
    def default(o):
        if isinstance(o, Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        raise TypeError(type(o))
    return json.dumps(value, ensure_ascii=False, default=default)
