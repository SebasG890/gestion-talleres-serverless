# API de gestión de talleres

Este documento resume el contrato de la API. El contrato común del proyecto es la referencia para los nombres de campos, permisos y respuestas.

## URL pública

La API se publica bajo la distribución de CloudFront:

`https://<dominio-cloudfront>/api`

Reemplaza `<dominio-cloudfront>` por el dominio que aparezca en el output `WorkshopsFrontendURL` de CloudFormation después del despliegue. Las rutas públicas mantienen el prefijo `/api`.

## Autenticación

Las rutas protegidas reciben el ID token JWT de Cognito en el encabezado:

`Authorization: Bearer <id_token>`

Las rutas de administración requieren que el usuario autenticado pertenezca al grupo Cognito `admin`. La identidad del estudiante que se inscribe se obtiene del token; el cliente no debe enviar un `userId` para elegir otra identidad.

## Formato de respuestas

Las respuestas JSON usan `Content-Type: application/json`. Los errores usan `Content-Type: application/problem+json`.

## Rutas

| Método | Ruta | Acceso | Resultado esperado |
|---|---|---|---|
| GET | `/api/healthz` | Público | `200` y `{"status":"ok"}` |
| GET | `/api/workshops?limit=10&cursor=...` | Público | `200` con talleres y `nextCursor` |
| GET | `/api/workshops/{id}` | Público | `200` con el taller o `404` |
| POST | `/api/workshops` | Grupo Cognito `admin` | `201` con el taller creado |
| PUT | `/api/workshops/{id}` | Grupo Cognito `admin` | `200` con el taller actualizado |
| DELETE | `/api/workshops/{id}` | Grupo Cognito `admin` | `204`; el taller queda cancelado |
| POST | `/api/workshops/{id}/register` | Usuario autenticado | `201` al inscribirse; `409` si ya se inscribió, el taller está lleno o cancelado |

## OpenAPI

```yaml
openapi: 3.0.3
info:
  title: API de gestión de talleres
  version: 1.0.0
  description: API serverless para consultar talleres, administrarlos e inscribir usuarios.
servers:
  - url: https://{cloudFrontDomain}
    variables:
      cloudFrontDomain:
        default: TU_DOMINIO_CLOUDFRONT
        description: Dominio de CloudFront mostrado en el output WorkshopsFrontendURL.
paths:
  /api/healthz:
    get:
      summary: Comprobar el estado de la API
      operationId: healthCheck
      responses:
        '200':
          description: La API está disponible.
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: ok
                required:
                  - status

  /api/workshops:
    get:
      summary: Listar talleres
      operationId: listWorkshops
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            default: 10
        - name: cursor
          in: query
          required: false
          description: Cursor opaco devuelto por la página anterior.
          schema:
            type: string
      responses:
        '200':
          description: Página de talleres.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/WorkshopList'
        '400':
          $ref: '#/components/responses/BadRequest'

    post:
      summary: Crear un taller
      operationId: createWorkshop
      security:
        - CognitoJWT: []
      description: Requiere un usuario autenticado del grupo Cognito admin.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WorkshopInput'
      responses:
        '201':
          description: Taller creado.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Workshop'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'

  /api/workshops/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Obtener un taller
      operationId: getWorkshop
      responses:
        '200':
          description: Taller encontrado.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Workshop'
        '404':
          $ref: '#/components/responses/NotFound'

    put:
      summary: Actualizar un taller
      operationId: updateWorkshop
      security:
        - CognitoJWT: []
      description: Requiere un usuario autenticado del grupo Cognito admin.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WorkshopInput'
      responses:
        '200':
          description: Taller actualizado.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Workshop'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

    delete:
      summary: Cancelar un taller
      operationId: cancelWorkshop
      security:
        - CognitoJWT: []
      description: Requiere un usuario autenticado del grupo Cognito admin. Cambia el estado a cancelled; no elimina físicamente el registro.
      responses:
        '204':
          description: Taller cancelado. La respuesta no tiene cuerpo.
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

  /api/workshops/{id}/register:
    post:
      summary: Inscribirse en un taller
      operationId: registerForWorkshop
      security:
        - CognitoJWT: []
      description: Requiere un usuario autenticado. La API obtiene el userId del claim sub de Cognito; no lo envíes en el cuerpo.
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '201':
          description: Inscripción creada. El contrato común no especifica el cuerpo de esta respuesta.
        '401':
          $ref: '#/components/responses/Unauthorized'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'

components:
  securitySchemes:
    CognitoJWT:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: ID token JWT emitido por Cognito.

  schemas:
    WorkshopInput:
      type: object
      required:
        - name
        - description
        - category
        - location
        - startAt
        - endAt
        - capacity
      properties:
        name:
          type: string
          example: Introducción a AWS
        description:
          type: string
          example: Práctica guiada
        category:
          type: string
          example: Tecnología
        location:
          type: string
          example: Aula 3
        startAt:
          type: string
          format: date-time
          example: '2027-01-20T15:00:00Z'
        endAt:
          type: string
          format: date-time
          example: '2027-01-20T17:00:00Z'
        capacity:
          type: integer
          minimum: 1
          example: 25

    Workshop:
      allOf:
        - $ref: '#/components/schemas/WorkshopInput'
        - type: object
          required:
            - id
            - status
            - registeredCount
            - createdAt
            - updatedAt
          properties:
            id:
              type: string
            status:
              type: string
              example: scheduled
            registeredCount:
              type: integer
              minimum: 0
            createdAt:
              type: string
              format: date-time
            updatedAt:
              type: string
              format: date-time

    WorkshopList:
      type: object
      required:
        - items
        - nextCursor
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Workshop'
        nextCursor:
          type: string
          nullable: true
          example: null

    Problem:
      type: object
      required:
        - type
        - title
        - status
        - detail
      properties:
        type:
          type: string
          example: about:blank
        title:
          type: string
          example: Solicitud inválida
        status:
          type: integer
          example: 400
        detail:
          type: string
          example: Revisa los campos enviados.

  responses:
    BadRequest:
      description: Solicitud inválida.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unauthorized:
      description: Falta autenticación válida.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Forbidden:
      description: El usuario no tiene permisos suficientes.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    NotFound:
      description: El recurso no existe.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Conflict:
      description: La inscripción se repite o el taller está lleno o cancelado.
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

## Ejemplos

### Consultar talleres

```bash
curl "https://TU_DOMINIO_CLOUDFRONT/api/workshops?limit=10"
```

### Crear un taller

Requiere un ID token JWT de Cognito perteneciente a un usuario del grupo `admin`.

```bash
curl -X POST "https://TU_DOMINIO_CLOUDFRONT/api/workshops" \
  -H "Authorization: Bearer TU_TOKEN_COGNITO" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Introducción a AWS",
    "description": "Práctica guiada",
    "category": "Tecnología",
    "location": "Aula 3",
    "startAt": "2027-01-20T15:00:00Z",
    "endAt": "2027-01-20T17:00:00Z",
    "capacity": 25
  }'
```

### Inscribirse

La API obtiene la identidad del usuario del token. No envíes `userId` en la solicitud.

```bash
curl -X POST "https://TU_DOMINIO_CLOUDFRONT/api/workshops/ID_DEL_TALLER/register" \
  -H "Authorization: Bearer TU_TOKEN_COGNITO"
```

### Ejemplo de error

```json
{
  "type": "about:blank",
  "title": "Conflicto",
  "status": 409,
  "detail": "El usuario ya está inscrito o el taller no admite más inscripciones."
}
```

## Códigos de error

| Código | Significado |
|---|---|
| `400` | Solicitud inválida. |
| `401` | Falta autenticación válida. |
| `403` | El usuario no tiene permisos suficientes. |
| `404` | No se encontró el taller. |
| `409` | Inscripción repetida, taller lleno o taller cancelado. |
| `500` | Error inesperado. |
