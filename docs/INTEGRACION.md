# Lista de integración del proyecto

La plantilla SAM está en `template.yaml`. El contrato común está en
`docs/contrato.md`. Las partes deben seguir ese contrato.

## Persona 2 — Backend

- [ ] Recibir `backend/app.py`, `backend/notify.py` y `backend/reminder.py`.
- [ ] Recibir `docs/openapi.yaml` y `docs/api.md`.
- [ ] Recibir la colección exportada de Postman en `postman/`.
- [ ] Confirmar los nombres de los handlers y los permisos AWS que necesita cada función.
- [ ] Revisar que las rutas, campos y respuestas coincidan con `docs/contrato.md`.

## Persona 3 — Frontend y operación

- [ ] Recibir los archivos de la web dentro de `frontend/`.
- [ ] Recibir `docs/operacion.md` y `docs/costos.md`.
- [ ] Confirmar las variables públicas que necesita la web: URL de API y datos de Cognito.
- [ ] Revisar que las rutas y campos coincidan con `docs/contrato.md`.

## Integración — Persona 1

- [x] Crear y validar `template.yaml`.
- [ ] Revisar las entregas antes de integrarlas.
- [ ] Conectar los handlers y rutas del backend en SAM.
- [ ] Confirmar que el frontend usa las rutas públicas configuradas.
- [ ] Ejecutar `sam validate --lint --region us-east-1`.
- [ ] Ejecutar `sam build --region us-east-1`.
- [ ] Revisar los recursos y posibles costos antes de desplegar.
- [ ] Desplegar en AWS solo cuando el código esté integrado y revisado.

## Entregas

| Parte | Recibida | Revisada | Integrada |
|---|---|---|---|
| Backend | No | No | No |
| Frontend y operación | No | No | No |
| Colección Postman | No | No | No |

No incluir contraseñas, tokens, claves AWS ni archivos `.env` en GitHub.
No ejecutar `sam deploy` hasta completar la revisión.