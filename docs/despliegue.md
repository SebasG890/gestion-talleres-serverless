# Construcción y despliegue

## Estado actual

En la rama local `feature/review-claude-delivery`, las 11 pruebas pasan con Python 3.12, `sam validate --lint --region us-east-1` valida la plantilla y `sam build --region us-east-1` construye las tres funciones.

Esta rama todavía no se ha subido ni desplegado en AWS. Revisa e integra las partes de los compañeros antes del despliegue.

El workflow de GitHub Actions valida la plantilla y construye el proyecto cuando encuentra los handlers. No despliega recursos en AWS.

## Requisitos antes del despliegue

- Estar en la raíz del repositorio, donde están `template.yaml` y `samconfig.toml`, si ya existe.
- Tener los handlers indicados en `template.yaml`: `backend/app.py`, `backend/notify.py` y `backend/reminder.py`.
- Tener los archivos del frontend dentro de `frontend/`, incluido `index.html` y el callback de Cognito.
- Tener una dirección de remitente verificada en SES para proporcionar el parámetro `SenderEmail`.
- Haber revisado que el código respete `docs/contrato.md`.
- Usar la región `us-east-1` y el nombre de pila `workshops-dev`.
- Confirmar que las credenciales CLI apuntan a la cuenta AWS correcta y no guardar credenciales en Git.

## 1. Confirmar la identidad de AWS

Antes de un despliegue, comprueba el perfil configurado:

`aws sts get-caller-identity --profile talleres`

Confirma que el resultado corresponda a la cuenta del proyecto `485237569034`. Si muestra otra cuenta, detente y corrige el perfil antes de continuar.

## 2. Validar la plantilla

Desde la raíz del repositorio, ejecuta:

`sam validate --lint --region us-east-1`

La salida esperada indica que `template.yaml` es una plantilla SAM válida.

## 3. Construir el proyecto

Cuando los archivos de las funciones ya existan, ejecuta:

`sam build`

SAM prepara los artefactos de las funciones en `.aws-sam/build/`. Si el comando falla porque no encuentra un handler o una dependencia, no despliegues: corrige primero la ruta indicada en `template.yaml` o integra el archivo faltante.

## 4. Primer despliegue de desarrollo

Este paso crea o actualiza recursos reales en AWS. Confirma primero que la plantilla y el código estén completos y que el costo esperado esté revisado.

Ejecuta:

`sam deploy --guided --profile talleres --region us-east-1`

Cuando SAM pregunte:

- **Stack Name**: escribe `workshops-dev`.
- **AWS Region**: escribe `us-east-1`.
- **SenderEmail**: escribe la dirección de remitente verificada en SES.
- **Confirm changes before deploy**: responde `Y`.
- **Allow SAM CLI IAM role creation**: responde `Y` si la cuenta autoriza la creación de los roles de ejecución de Lambda.
- **Disable rollback**: responde `N`.
- **Save arguments to configuration file**: responde `Y`.

Revisa el resumen antes de confirmar el despliegue. Si aparece una cuenta, región, pila o recurso que no reconoces, cancela el proceso.

La primera ejecución guiada guarda la configuración en `samconfig.toml`. Revisa ese archivo antes de subirlo a Git; nunca debe contener claves secretas.

## 5. Despliegues posteriores

Después de cambiar código o infraestructura:

1. Ejecuta `sam validate --lint --region us-east-1`.
2. Ejecuta `sam build`.
3. Revisa los cambios de la plantilla.
4. Ejecuta `sam deploy --profile talleres --region us-east-1`.

SAM usa los artefactos del último `sam build`; repite la construcción después de cambiar el código.

## 6. Consultar los outputs de CloudFormation

Después de que CloudFormation indique que la pila terminó correctamente, consulta los outputs:

`aws cloudformation describe-stacks --stack-name workshops-dev --query "Stacks[0].Outputs" --output table --region us-east-1 --profile talleres`

Anota la URL de CloudFront y el nombre del bucket del frontend. No publiques ARNs ni identificadores que no sean necesarios para la demostración.

## 7. Publicar el frontend estático

Cuando el frontend esté listo y la pila exista, reemplaza `NOMBRE_DEL_BUCKET` por el valor de `WorkshopsFrontendBucketName` y ejecuta:

`aws s3 sync frontend/ s3://NOMBRE_DEL_BUCKET --region us-east-1 --profile talleres`

Luego abre la URL de CloudFront obtenida en los outputs y revisa que cargue la página.

## 8. CI/CD de GitHub

`.github/workflows/validate-sam.yml` ejecuta la validación de plantilla en GitHub Actions. Ese workflow no ejecuta `sam build` ni `sam deploy`.

El despliegue automatizado con GitHub Actions requiere configurar un rol de IAM con OpenID Connect, limitarlo al repositorio y a la rama permitida, y agregar el ARN del rol como configuración protegida. No se deben guardar claves de AWS en GitHub Secrets. La configuración del rol OIDC para despliegue automático queda pendiente.

## Referencias oficiales

- Introducción al despliegue con AWS SAM: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-deploy.html
- Construcción de aplicaciones con AWS SAM: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli-build.html
