# Contrato común del proyecto Talleres

Este archivo define cómo se conectan la web, la API y la infraestructura. Las tres personas deben respetar estos nombres y formatos.

## 1. Configuración del proyecto

- Región AWS: `us-east-1`
- Pila de desarrollo: `workshops-dev`
- Etapa de API Gateway: `dev`
- Runtime de Lambda: Python 3.12
- Frontend: HTML, CSS y JavaScript
- La web se publica en S3 privado y se sirve mediante CloudFront.
- La web llama a la API mediante rutas relativas que comienzan con `/api`.
- El proyecto usa Cognito para iniciar sesión y DynamoDB para guardar talleres e inscripciones.
- No se desplegará un entorno `prod` para la demostración.

## 2. Rutas de la API

Todas las respuestas JSON deben incluir el encabezado `Content-Type: application/json`, salvo los errores, que usarán `application/problem+json`.

| Método | Ruta | Acceso | Respuesta esperada |
|---|---|---|---|
| GET | `/api/healthz` | Público | `200` con `{"status":"ok"}` |
| GET | `/api/workshops?limit=10&cursor=...` | Público | `200` con `{"items":[...],"nextCursor":null}` |
| GET | `/api/workshops/{id}` | Público | `200` con el taller o `404` |
| POST | `/api/workshops` | Usuario del grupo Cognito `admin` | `201` con el taller creado |
| PUT | `/api/workshops/{id}` | Usuario del grupo Cognito `admin` | `200` con el taller actualizado |
| DELETE | `/api/workshops/{id}` | Usuario del grupo Cognito `admin` | `204`, cuerpo vacío; el taller queda cancelado |
| POST | `/api/workshops/{id}/register` | Usuario autenticado | `201` al inscribirse; `409` si repite, está lleno o cancelado |

En la URL pública de CloudFront, las rutas conservan el prefijo `/api`. El origen de API Gateway utiliza la etapa `dev`.

## 3. Formato de un taller

Los campos que el cliente envía al crear un taller son:

```json
{
  "name": "Introducción a AWS",
  "description": "Práctica guiada",
  "category": "Tecnología",
  "location": "Aula 3",
  "startAt": "2027-01-20T15:00:00Z",
  "endAt": "2027-01-20T17:00:00Z",
  "capacity": 25
}

```

## 4. Modelo de datos en DynamoDB

La tabla se llama `workshops` y utiliza una clave compuesta:

- Taller: `PK=WORKSHOP#<id>` y `SK=META`.
- Inscripción: `PK=WORKSHOP#<id>` y `SK=REG#USER#<sub-de-cognito>`.
- El índice `GSI1` usa `GSI1PK=WORKSHOP#ALL` y `GSI1SK=<startAt>` para listar talleres por fecha.

El registro de un taller contiene `id`, `name`, `description`, `category`, `location`, `startAt`, `endAt`, `status`, `capacity`, `registeredCount`, `createdAt` y `updatedAt`.

El registro de una inscripción contiene `userId` —el `sub` de Cognito— y `registeredAt`. No se elimina físicamente un taller: al cancelarlo, su estado cambia a `cancelled`.

## 5. Autenticación y permisos

- `GET /api/healthz`, `GET /api/workshops` y `GET /api/workshops/{id}` son públicos.
- `POST /api/workshops`, `PUT /api/workshops/{id}` y `DELETE /api/workshops/{id}` requieren un usuario autenticado del grupo Cognito `admin`.
- `POST /api/workshops/{id}/register` requiere un usuario autenticado.
- La API obtiene la identidad del usuario desde los claims validados por Cognito. No confía en un `userId` o rol enviado en el cuerpo de la solicitud.

## 6. Formato de errores

Los errores usan el encabezado `Content-Type: application/problem+json` y este formato:

```json
{
  "type": "about:blank",
  "title": "Descripción breve",
  "status": 400,
  "detail": "Explicación del problema"
}
```

Códigos principales: `400` solicitud inválida, `401` falta autenticación, `403` permisos insuficientes, `404` recurso inexistente, `409` conflicto —por ejemplo, inscripción repetida o taller lleno— y `500` error inesperado.

## 7. Eventos

EventBridge usa estos tipos de evento:

- `WORKSHOP_CREATED`, emitido al crear un taller. Incluye `workshopId` y `startAt`.
- `STUDENT_REGISTERED`, emitido al confirmar una inscripción. Incluye `workshopId`, `studentId` —el `sub` de Cognito— y `registeredAt`.

Las notificaciones de demostración se envían mediante SNS. No se deben incluir tokens, contraseñas ni datos personales innecesarios en los eventos o logs.

## 8. Variables de entorno de Lambda

Los handlers reciben estos nombres cuando los necesiten:

- `TABLE_NAME`: nombre de la tabla DynamoDB.
- `EVENT_BUS_NAME`: nombre del bus de EventBridge.
- `TOPIC_ARN`: ARN del tema SNS.
- `SCHEDULE_GROUP_NAME`: grupo de EventBridge Scheduler usado por la API.
- `REMINDER_FUNCTION_ARN`: ARN de la Lambda que envía recordatorios.
- `SCHEDULER_ROLE_ARN`: rol que Scheduler usa para invocar la Lambda de recordatorios.
- `USER_POOL_ID`: grupo de usuarios Cognito que consulta la Lambda de recordatorios.
- `SENDER_EMAIL`: dirección verificada en SES usada como remitente.

Las credenciales de AWS las proporciona el rol de ejecución de Lambda. No se guardan claves de AWS en el código ni en GitHub.