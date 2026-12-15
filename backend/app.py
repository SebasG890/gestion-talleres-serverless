"""API de talleres: un único handler enruta las siete rutas de docs/contrato.md."""
import base64
import binascii
import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from common import (client, now_iso, parse_iso, registration_sk, table, to_json,
                    workshop_pk)

log = logging.getLogger()
log.setLevel(logging.INFO)

PUBLIC_FIELDS = ("id", "name", "description", "category", "location", "startAt",
                 "endAt", "status", "capacity", "registeredCount", "createdAt", "updatedAt")
TEXT_FIELDS = {"name": 120, "description": 2000, "category": 60, "location": 120}
MAX_CAPACITY = 1000
MAX_LIMIT = 50
REMINDER_LEAD = timedelta(hours=24)
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")


class ApiError(Exception):
    # Guarda el estado HTTP y los detalles de un error que se devolverá al navegador.
    def __init__(self, status, title, detail, code=None):
        super().__init__(detail)
        self.status, self.title, self.detail, self.code = status, title, detail, code


# ---------- respuestas ----------

# Construye la respuesta HTTP con un cuerpo JSON.
def json_response(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "application/json"},
            "body": to_json(body)}


# Convierte un error esperado en una respuesta JSON con detalles del problema.
def problem(err):
    body = {"type": "about:blank", "title": err.title, "status": err.status, "detail": err.detail}
    if err.code:
        body["code"] = err.code  # miembro de extensión RFC 9457, útil para la web
    return {"statusCode": err.status, "headers": {"Content-Type": "application/problem+json"},
            "body": to_json(body)}


# Selecciona los campos del taller que se pueden devolver al navegador.
def public(item):
    return {k: item[k] for k in PUBLIC_FIELDS if k in item}


# ---------- identidad (claims ya validados por el autorizador Cognito de API Gateway) ----------

# Lee la identidad que el autorizador Cognito ya validó para esta solicitud.
def claims_of(event):
    return ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}


# Convierte los grupos Cognito recibidos en una colección de nombres.
def groups_of(claims):
    raw = claims.get("cognito:groups", "")
    if isinstance(raw, list):
        return set(raw)
    # En REST API llega como texto: "admin" o "[admin otro]"
    return {g for g in re.split(r"[\s,\[\]]+", str(raw)) if g}


# Exige una identidad autenticada y devuelve sus datos del token.
def require_user(event):
    claims = claims_of(event)
    if not claims.get("sub"):
        raise ApiError(401, "No autenticado", "Inicia sesión para continuar.")
    return claims


# Exige que el usuario autenticado pertenezca al grupo admin.
def require_admin(event):
    claims = require_user(event)
    if "admin" not in groups_of(claims):
        raise ApiError(403, "Permisos insuficientes", "Esta acción requiere el grupo admin.")
    return claims


# ---------- validación ----------

# Decodifica el cuerpo de la solicitud y comprueba que sea un objeto JSON.
def parse_body(event):
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        raise ApiError(400, "Solicitud inválida", "El cuerpo debe ser JSON válido.")
    if not isinstance(data, dict):
        raise ApiError(400, "Solicitud inválida", "El cuerpo debe ser un objeto JSON.")
    return data


# Valida la fecha UTC recibida y la normaliza al formato usado en la tabla.
def normalize_dt(value, field):
    if not isinstance(value, str) or not ISO_RE.match(value):
        raise ApiError(400, "Solicitud inválida",
                       f"{field} debe tener formato ISO 8601 en UTC, p. ej. 2027-01-20T15:00:00Z.")
    try:
        dt = datetime.strptime(value[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        raise ApiError(400, "Solicitud inválida", f"{field} no es una fecha válida.")
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


# Comprueba los campos, las fechas y la capacidad antes de guardar un taller.
def validate_workshop(data):
    out = {}
    for field, max_len in TEXT_FIELDS.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ApiError(400, "Solicitud inválida", f"El campo {field} es obligatorio.")
        if len(value.strip()) > max_len:
            raise ApiError(400, "Solicitud inválida", f"{field} admite hasta {max_len} caracteres.")
        out[field] = value.strip()
    out["startAt"] = normalize_dt(data.get("startAt"), "startAt")
    out["endAt"] = normalize_dt(data.get("endAt"), "endAt")
    if out["endAt"] <= out["startAt"]:
        raise ApiError(400, "Solicitud inválida", "endAt debe ser posterior a startAt.")
    capacity = data.get("capacity")
    if isinstance(capacity, bool) or not isinstance(capacity, int) or not 1 <= capacity <= MAX_CAPACITY:
        raise ApiError(400, "Solicitud inválida", f"capacity debe ser un entero entre 1 y {MAX_CAPACITY}.")
    out["capacity"] = capacity
    return out


# Busca los datos principales del taller o devuelve un error si no existe.
def get_workshop(workshop_id):
    item = table().get_item(Key={"PK": workshop_pk(workshop_id), "SK": "META"}).get("Item")
    if not item:
        raise ApiError(404, "No encontrado", "El taller no existe.")
    return item


# ---------- eventos y recordatorio ----------

def put_event(detail_type, detail):
    """Publica en EventBridge. Si falla, se registra sin deshacer la escritura ya confirmada."""
    try:
        resp = client("events").put_events(Entries=[{
            "EventBusName": os.environ["EVENT_BUS_NAME"], "Source": "workshops.api",
            "DetailType": detail_type, "Detail": json.dumps(detail)}])
        if resp.get("FailedEntryCount"):
            log.error("EventBridge rechazó %s: %s", detail_type, resp.get("Entries"))
    except ClientError:
        log.exception("No se pudo publicar %s", detail_type)


# Genera el nombre estable del recordatorio de un taller.
def schedule_name(workshop_id):
    return f"reminder-{workshop_id}"


# Elimina el horario pendiente del taller e ignora si ya no existe.
def delete_reminder(workshop_id):
    group = os.environ.get("SCHEDULE_GROUP_NAME")
    if not group:
        return
    try:
        client("scheduler").delete_schedule(Name=schedule_name(workshop_id), GroupName=group)
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceNotFoundException":
            log.exception("No se pudo anular el recordatorio de %s", workshop_id)


def sync_reminder(workshop_id, start_at):
    """Programa (o reprograma) el recordatorio para startAt - 24 h y guarda el resultado."""
    group = os.environ.get("SCHEDULE_GROUP_NAME")
    run_at = parse_iso(start_at) - REMINDER_LEAD
    if not group:
        status = "disabled"
    elif run_at <= datetime.now(timezone.utc) + timedelta(minutes=1):
        delete_reminder(workshop_id)
        status = "too_late"
        log.warning("Taller %s: la hora del aviso de 24 h (%s) ya pasó; no se programa.",
                    workshop_id, run_at.isoformat())
    else:
        params = {
            "Name": schedule_name(workshop_id), "GroupName": group,
            "ScheduleExpression": f"at({run_at:%Y-%m-%dT%H:%M:%S})",
            "ScheduleExpressionTimezone": "UTC",
            "FlexibleTimeWindow": {"Mode": "OFF"},
            "ActionAfterCompletion": "DELETE",
            "Target": {
                "Arn": os.environ["REMINDER_FUNCTION_ARN"],
                "RoleArn": os.environ["SCHEDULER_ROLE_ARN"],
                "Input": json.dumps({"workshopId": workshop_id, "startAt": start_at}),
                "RetryPolicy": {"MaximumRetryAttempts": 3, "MaximumEventAgeInSeconds": 3600},
            },
        }
        try:
            try:
                client("scheduler").update_schedule(**params)
            except ClientError as e:
                if e.response["Error"]["Code"] != "ResourceNotFoundException":
                    raise
                client("scheduler").create_schedule(**params)
            status = "scheduled"
        except ClientError:
            log.exception("No se pudo programar el recordatorio de %s", workshop_id)
            status = "error"
    table().update_item(
        Key={"PK": workshop_pk(workshop_id), "SK": "META"},
        UpdateExpression="SET reminderStatus = :s, reminderAt = :r",
        ExpressionAttributeValues={":s": status, ":r": run_at.strftime("%Y-%m-%dT%H:%M:%SZ")})
    return status


# ---------- rutas ----------

# Responde que el handler de la API está disponible.
def healthz(event, _id):
    return json_response(200, {"status": "ok"})


# Codifica la clave de continuación de DynamoDB para enviarla al navegador.
def encode_cursor(key):
    return base64.urlsafe_b64encode(to_json(key).encode()).decode()


# Recupera y valida la clave de continuación recibida en el catálogo.
def decode_cursor(cursor):
    try:
        key = json.loads(base64.urlsafe_b64decode(cursor.encode()))
    except (ValueError, binascii.Error):
        key = None
    if (not isinstance(key, dict) or set(key) != {"PK", "SK", "GSI1PK", "GSI1SK"}
            or key.get("GSI1PK") != "WORKSHOP#ALL" or not all(isinstance(v, str) for v in key.values())):
        raise ApiError(400, "Solicitud inválida", "El cursor no es válido.")
    return key


# Consulta una página de talleres ordenados por fecha y devuelve el siguiente cursor.
def list_workshops(event, _id):
    qs = event.get("queryStringParameters") or {}
    try:
        limit = int(qs.get("limit", 10))
    except ValueError:
        limit = 0
    if not 1 <= limit <= MAX_LIMIT:
        raise ApiError(400, "Solicitud inválida", f"limit debe estar entre 1 y {MAX_LIMIT}.")
    kwargs = {"IndexName": "GSI1", "KeyConditionExpression": Key("GSI1PK").eq("WORKSHOP#ALL"),
              "Limit": limit}
    if qs.get("cursor"):
        kwargs["ExclusiveStartKey"] = decode_cursor(qs["cursor"])
    resp = table().query(**kwargs)
    last = resp.get("LastEvaluatedKey")
    return json_response(200, {"items": [public(i) for i in resp.get("Items", [])],
                               "nextCursor": encode_cursor(last) if last else None})


# Devuelve los campos públicos de un taller.
def get_one(event, workshop_id):
    return json_response(200, public(get_workshop(workshop_id)))


# Crea un taller como administrador, programa su aviso y publica el evento de creación.
def create_workshop(event, _id):
    require_admin(event)
    data = validate_workshop(parse_body(event))
    workshop_id, now = str(uuid.uuid4()), now_iso()
    item = {"PK": workshop_pk(workshop_id), "SK": "META", "GSI1PK": "WORKSHOP#ALL",
            "GSI1SK": data["startAt"], "id": workshop_id, **data, "status": "scheduled",
            "registeredCount": 0, "createdAt": now, "updatedAt": now}
    table().put_item(Item=item, ConditionExpression="attribute_not_exists(PK)")
    sync_reminder(workshop_id, data["startAt"])
    put_event("WORKSHOP_CREATED", {"workshopId": workshop_id, "startAt": data["startAt"]})
    return json_response(201, public(item))


# Actualiza el taller y reprograma el aviso si cambia la fecha de inicio.
def update_workshop(event, workshop_id):
    require_admin(event)
    data = validate_workshop(parse_body(event))
    old = get_workshop(workshop_id)
    if old.get("status") == "cancelled":
        raise ApiError(409, "Taller cancelado", "No se puede editar un taller cancelado.", "CANCELLED")
    names = {f"#{k}": k for k in data}
    values = {f":{k}": v for k, v in data.items()}
    sets = ", ".join(f"#{k} = :{k}" for k in data)
    try:
        resp = table().update_item(
            Key={"PK": workshop_pk(workshop_id), "SK": "META"},
            UpdateExpression=f"SET {sets}, GSI1SK = :startAt, updatedAt = :now",
            ConditionExpression="attribute_exists(PK) AND #st = :sched AND registeredCount <= :capacity",
            ExpressionAttributeNames={**names, "#st": "status"},
            ExpressionAttributeValues={**values, ":now": now_iso(), ":sched": "scheduled"},
            ReturnValues="ALL_NEW")
    except ClientError as e:
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        current = get_workshop(workshop_id)
        if current.get("status") == "cancelled":
            raise ApiError(409, "Taller cancelado", "No se puede editar un taller cancelado.", "CANCELLED")
        raise ApiError(409, "Capacidad insuficiente",
                       f"Ya hay {current['registeredCount']} inscritos; la capacidad no puede ser menor.",
                       "CAPACITY_BELOW_REGISTERED")
    if data["startAt"] != old["startAt"]:
        sync_reminder(workshop_id, data["startAt"])
    return json_response(200, public(resp["Attributes"]))


# Marca el taller como cancelado y elimina su recordatorio pendiente.
def cancel_workshop(event, workshop_id):
    require_admin(event)
    item = get_workshop(workshop_id)
    if item.get("status") != "cancelled":
        table().update_item(
            Key={"PK": workshop_pk(workshop_id), "SK": "META"},
            UpdateExpression="SET #st = :c, updatedAt = :now, reminderStatus = :rs",
            ConditionExpression="attribute_exists(PK)",
            ExpressionAttributeNames={"#st": "status"},
            ExpressionAttributeValues={":c": "cancelled", ":now": now_iso(), ":rs": "cancelled"})
        delete_reminder(workshop_id)
    return {"statusCode": 204, "headers": {}, "body": ""}


# Guarda la inscripción y aumenta el contador en una sola transacción, respetando los cupos.
def register(event, workshop_id):
    claims = require_user(event)
    sub = claims["sub"]
    get_workshop(workshop_id)  # 404 temprano; la garantía real es la transacción
    tname, pk, registered_at = os.environ["TABLE_NAME"], workshop_pk(workshop_id), now_iso()
    try:
        client("dynamodb").transact_write_items(TransactItems=[
            {"Put": {"TableName": tname,
                     "Item": {"PK": {"S": pk}, "SK": {"S": registration_sk(sub)},
                              "userId": {"S": sub}, "registeredAt": {"S": registered_at}},
                     "ConditionExpression": "attribute_not_exists(PK)"}},
            {"Update": {"TableName": tname, "Key": {"PK": {"S": pk}, "SK": {"S": "META"}},
                        "UpdateExpression": "SET registeredCount = registeredCount + :one",
                        "ConditionExpression": "attribute_exists(PK) AND #st = :sched AND registeredCount < #cap",
                        "ExpressionAttributeNames": {"#st": "status", "#cap": "capacity"},
                        "ExpressionAttributeValues": {":one": {"N": "1"}, ":sched": {"S": "scheduled"}}}},
        ])
    except ClientError as e:
        if e.response["Error"]["Code"] != "TransactionCanceledException":
            raise
        raise registration_conflict(workshop_id, sub)
    put_event("STUDENT_REGISTERED",
              {"workshopId": workshop_id, "studentId": sub, "registeredAt": registered_at})
    return json_response(201, {"workshopId": workshop_id, "registeredAt": registered_at,
                               "status": "confirmed"})


def registration_conflict(workshop_id, sub):
    """Tras cancelar la transacción, explica el motivo con una lectura consistente."""
    t = table()
    if t.get_item(Key={"PK": workshop_pk(workshop_id), "SK": registration_sk(sub)},
                  ConsistentRead=True).get("Item"):
        return ApiError(409, "Ya inscrito", "Ya estás inscrito en este taller.", "ALREADY_REGISTERED")
    item = t.get_item(Key={"PK": workshop_pk(workshop_id), "SK": "META"}, ConsistentRead=True).get("Item")
    if not item:
        return ApiError(404, "No encontrado", "El taller no existe.")
    if item.get("status") == "cancelled":
        return ApiError(409, "Taller cancelado", "El taller fue cancelado.", "CANCELLED")
    return ApiError(409, "Taller lleno", "El taller no tiene cupos disponibles.", "FULL")


ROUTES = {
    ("GET", "/api/healthz"): healthz,
    ("GET", "/api/workshops"): list_workshops,
    ("POST", "/api/workshops"): create_workshop,
    ("GET", "/api/workshops/{id}"): get_one,
    ("PUT", "/api/workshops/{id}"): update_workshop,
    ("DELETE", "/api/workshops/{id}"): cancel_workshop,
    ("POST", "/api/workshops/{id}/register"): register,
}


# Dirige cada solicitud HTTP a su función y convierte las excepciones en respuestas.
def lambda_handler(event, context):
    method = event.get("httpMethod", "")
    resource = event.get("resource") or ""
    workshop_id = (event.get("pathParameters") or {}).get("id")
    handler = ROUTES.get((method, resource))
    try:
        if not handler:
            raise ApiError(404, "No encontrado", "Ruta no disponible.")
        return handler(event, workshop_id)
    except ApiError as err:
        return problem(err)
    except Exception:
        log.exception("Error inesperado en %s %s", method, resource)
        return problem(ApiError(500, "Error interno", "Ocurrió un error inesperado."))
