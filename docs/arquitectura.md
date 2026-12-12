# Arquitectura de la aplicación de talleres

## Propósito y alcance

La aplicación permite consultar talleres de formación, administrarlos e inscribir usuarios. Usa servicios serverless de AWS para servir la página web, atender la API y guardar los datos.

La primera versión se prepara para la demostración en la región `us-east-1`, en el entorno `dev`. No se crea un entorno `prod` separado.

## Diagrama de arquitectura

- Sitio web: Navegador → CloudFront y WAF → bucket privado de S3.
- Solicitudes de API: Navegador → CloudFront y WAF → API Gateway → Lambda de la API.
- Datos: Lambda de la API → DynamoDB.
- Autenticación: Cognito emite tokens para las rutas protegidas de API Gateway.
- Notificaciones: Lambda de la API → EventBridge → Lambda de notificaciones → SNS.

## Componentes y responsabilidades

| Componente | Responsabilidad |
|---|---|
| Amazon S3 | Guarda los archivos estáticos del frontend. El bucket es privado. |
| CloudFront | Entrega el frontend y dirige las solicitudes `/api/*` a API Gateway. |
| AWS WAF | Aplica reglas administradas comunes y un límite de solicitudes por IP. |
| API Gateway | Publica las rutas y conecta las solicitudes con la Lambda de la API. |
| AWS Lambda | Ejecuta la API, las notificaciones y el envío de recordatorios. |
| Amazon Cognito | Administra usuarios y tokens; el grupo `admin` identifica a los administradores. |
| Amazon DynamoDB | Guarda los talleres y las inscripciones. |
| Amazon EventBridge | Recibe eventos de la aplicación y activa la Lambda de notificaciones. EventBridge Scheduler programa los recordatorios. |
| Amazon SNS | Recibe las notificaciones publicadas por la Lambda. |
| Amazon SES | Envía por correo los recordatorios a los estudiantes inscritos. |
| Amazon CloudWatch | Guarda registros de las funciones y contiene una alarma para errores de la Lambda de API. |

## Recorrido de una solicitud

1. El usuario abre la URL de CloudFront.
2. CloudFront obtiene los archivos del frontend desde el bucket privado de S3.
3. Para una ruta que empieza por `/api/`, CloudFront envía la solicitud a API Gateway.
4. API Gateway invoca la Lambda de la API.
5. La Lambda consulta o actualiza DynamoDB según la operación solicitada.
6. Para los eventos definidos en la aplicación, la Lambda publica un evento en EventBridge.
7. EventBridge activa la Lambda de notificaciones, que publica el mensaje en SNS.
8. EventBridge Scheduler activa la Lambda de recordatorios 24 horas antes del taller. Esta consulta las inscripciones en DynamoDB, obtiene el correo verificado de Cognito y envía el recordatorio mediante SES.

## Datos

La tabla `workshops` usa una clave compuesta:

- `PK`: identifica el taller o usuario.
- `SK`: identifica el tipo de registro, como `META` o una inscripción.
- `GSI1`: permite consultar talleres por fecha mediante `GSI1PK` y `GSI1SK`.

Los nombres de claves y formatos de los registros se definen en [contrato.md](contrato.md).

## Seguridad

- El bucket de S3 bloquea el acceso público. CloudFront accede a sus archivos mediante Origin Access Control.
- CloudFront redirige el tráfico HTTP a HTTPS.
- WAF aplica reglas administradas comunes y un límite de solicitudes por IP.
- Cognito protege las rutas que requieren autenticación. Las operaciones administrativas requieren pertenecer al grupo `admin`.
- Las funciones Lambda reciben permisos para los recursos que necesitan. No se guardan claves de AWS en el código.
- DynamoDB tiene habilitado el cifrado del lado del servidor.
- Los registros no deben incluir contraseñas, tokens ni datos personales innecesarios.

## Observabilidad y alcance de esta versión

CloudWatch conserva los registros de las funciones por siete días y tiene una alarma para detectar errores de la Lambda de API.

Esta versión configura recordatorios programados con EventBridge Scheduler y envío mediante SES. No configura un dominio propio, un entorno `prod` ni despliegues blue/green. La cola DLQ de SQS se omitió porque el profesor confirmó que bastan los reintentos de EventBridge.
