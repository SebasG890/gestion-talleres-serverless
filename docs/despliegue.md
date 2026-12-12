# Construcción y despliegue

## Alcance de esta entrega

La aplicación se despliega en AWS en un único entorno: `dev`, con la pila `workshops-dev` en `us-east-1`. Se eligió este alcance para mantener bajos los costos. No se crea un entorno `prod` ni se configura AWS CodeDeploy o despliegue Blue/Green, de acuerdo con el alcance acordado para el proyecto.

La infraestructura está definida en `template.yaml` con AWS SAM. El frontend estático se almacena en un bucket privado de S3 y se publica mediante CloudFront. La API se expone a través de API Gateway y CloudFront en la ruta `/api/*`.

## Validación y pipeline

El workflow `.github/workflows/validate-sam.yml` usa GitHub Actions:

- En pushes a ramas de trabajo y en pull requests dirigidos a `dev`, ejecuta las pruebas del backend, valida la plantilla con `sam validate --lint` y construye el proyecto con `sam build`.
- Cuando esos pasos pasan y el cambio llega a `dev`, el trabajo `Deploy dev` se ejecuta automáticamente. Obtiene credenciales temporales de AWS mediante GitHub OIDC, despliega o actualiza la pila `workshops-dev` y sincroniza el contenido de `frontend/` con el bucket de S3 creado por la pila.

El workflow usa estas configuraciones de GitHub Actions: las variables `AWS_DEPLOY_ROLE_ARN`, `CFN_EXECUTION_ROLE_ARN` y `SAM_ARTIFACTS_BUCKET`, y el secreto `SENDER_EMAIL`. Los valores no se guardan en el repositorio. El repositorio no contiene credenciales de AWS.

El primer despliegue de la infraestructura se hizo de forma guiada con SAM. Para los cambios posteriores, el flujo normal es abrir un pull request hacia `dev`, esperar que pase la validación y fusionarlo. El push resultante a `dev` activa el despliegue automático. La ejecución de GitHub Actions permite revisar los resultados de `Validate application` y `Deploy dev`.

## Comandos locales de validación

Desde la raíz del repositorio se puede validar y construir antes de abrir un pull request:

```bash
sam validate --lint --region us-east-1
sam build --region us-east-1
```

Las pruebas unitarias del backend se ejecutan con Python 3.12 y las dependencias de prueba instaladas:

```bash
python -m pytest -q tests
```

La última verificación local registrada obtuvo 11 pruebas aprobadas, una plantilla SAM válida y una compilación SAM exitosa.

## Smoke test después del despliegue

Después de un despliegue exitoso, se comprobó manualmente el endpoint de salud a través de CloudFront:

```bash
curl -i https://d1jzo228c9aawg.cloudfront.net/api/healthz
```

La respuesta comprobada fue `HTTP 200` con el contenido `{"status": "ok"}`. Esta comprobación se ejecutó manualmente después del despliegue; el workflow no ejecuta este `curl` como paso automatizado.

## Revisar resultados del despliegue

En GitHub, abre la pestaña **Actions** del repositorio y selecciona la ejecución que se activó al fusionar el pull request en `dev`. Confirma que tanto `Validate application` como `Deploy dev` aparezcan exitosos.

La URL pública actual de CloudFront es:

`https://d1jzo228c9aawg.cloudfront.net`

Los outputs de CloudFormation también se pueden consultar desde la consola de AWS en `us-east-1`, dentro de la pila `workshops-dev`.

## Costos y recursos de CI/CD

El proyecto mantiene únicamente la pila `workshops-dev`; no despliega una pila `prod`. Tampoco configura CodeDeploy, aliases de Lambda para Blue/Green ni canary. Estas decisiones mantienen el alcance y el costo de la demostración reducidos.

El pipeline usa GitHub OIDC, un rol de despliegue y un bucket de artefactos de SAM. Estos recursos de CI/CD son independientes de la pila de la aplicación y deben revisarse también al limpiar los recursos de AWS después de la presentación.

## Referencias oficiales

- [Despliegue con AWS SAM](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-deploy.html)
- [Construcción con AWS SAM](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-build.html)
