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
