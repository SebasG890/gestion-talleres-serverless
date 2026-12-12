# Operación y recuperación

## Recursos de esta versión

- Región: `us-east-1`
- Pila: `workshops-dev`
- Tabla: `workshops-dev-workshops`
- Alarma de errores de la API: `workshops-dev-api-lambda-errors`
- Registros de la API: `/aws/lambda/workshops-dev-api`
- Registros de notificaciones: `/aws/lambda/workshops-dev-notify`
- Retención de registros: siete días

La alarma pasa a `ALARM` si la Lambda de la API registra al menos un error en el periodo evaluado de cinco minutos. La alarma se consulta en CloudWatch; esta plantilla no configura un aviso por correo para ella.

## Revisar una alarma de errores

1. Inicia sesión en AWS y selecciona la región **US East (N. Virginia) — `us-east-1`**.
2. En la barra de búsqueda de AWS, escribe **CloudWatch** y abre el servicio.
3. En el menú izquierdo, abre **Alarms** y luego **All alarms**.
4. Busca `workshops-dev-api-lambda-errors`.
5. Si el estado es `ALARM`, abre la alarma y revisa el gráfico y la hora en que ocurrió el error.
6. En otra pestaña, abre **CloudWatch > Logs > Log groups**.
7. Abre `/aws/lambda/workshops-dev-api`.
8. Entra al flujo de registros más reciente y busca la hora del error. Revisa el mensaje de excepción y el `requestId`.
9. Si el problema ocurrió durante un cambio reciente, revisa la ejecución más reciente de GitHub Actions y el commit desplegado.
10. Corrige el código o la configuración y vuelve a desplegar mediante el flujo aprobado. No elimines la pila para intentar corregir un error.

Para errores de notificaciones, repite la revisión usando el grupo `/aws/lambda/workshops-dev-notify`.

No copies tokens, contraseñas ni datos personales a incidencias, capturas públicas o registros de prueba.

## Crear una copia manual de DynamoDB

Haz una copia antes de cambios importantes o cuando necesites conservar un punto de recuperación para la demostración.

1. En AWS, confirma que la región seleccionada sea `us-east-1`.
2. Busca **DynamoDB** en la barra superior y abre el servicio.
3. En el menú izquierdo, selecciona **Backups**.
4. Selecciona **Create backup**.
5. Elige la opción para crear una copia de seguridad bajo demanda.
6. Selecciona la tabla `workshops-dev-workshops`.
7. Usa un nombre descriptivo, por ejemplo `workshops-dev-manual-YYYYMMDD`.
8. Confirma la creación y espera a que la copia aparezca como disponible en la lista de backups.

Las copias bajo demanda se cobran según el tamaño de los datos respaldados y el tiempo que se conservan. No crees copias repetidas sin necesitarlas; revisa y elimina las que ya no debas conservar. Consulta los precios vigentes antes de crear una copia: https://aws.amazon.com/dynamodb/pricing/

## Restaurar una copia en una tabla nueva

1. Abre **DynamoDB > Backups** en la región `us-east-1`.
2. Selecciona la copia correcta y confirma su nombre y fecha.
3. Elige **Restore**.
4. Introduce un nombre nuevo, por ejemplo `workshops-dev-workshops-restore-YYYYMMDD`.
5. Inicia la restauración y espera hasta que la tabla nueva esté activa.
6. Verifica los datos de la tabla restaurada antes de usarla.

La restauración crea una tabla nueva y no sobrescribe la tabla existente. Las etiquetas, alarmas de CloudWatch y permisos IAM deben revisarse y volver a configurarse en la tabla restaurada si se necesita ponerla en servicio.

La tabla de la aplicación está administrada por SAM/CloudFormation. Para cambiar la aplicación a una tabla restaurada, actualiza la infraestructura como código y revisa la variable `TABLE_NAME`; no cambies manualmente desde la consola una tabla administrada por CloudFormation. Conserva la tabla original hasta confirmar que la aplicación funciona con la nueva.

## Enlaces oficiales

- Crear copias de DynamoDB: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Backup.Tutorial.html
- Restaurar una tabla desde una copia: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Restore.Tutorial.html
- Precios de DynamoDB: https://aws.amazon.com/dynamodb/pricing/
