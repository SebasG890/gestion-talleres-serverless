# Costos y control del gasto

## Alcance de esta estimación

Esta estimación es orientativa para una demostración pequeña en `us-east-1`, con una sola distribución CloudFront, tráfico bajo y pocos usuarios. No sustituye una cotización de AWS.

No se puede calcular un total exacto hasta conocer el tráfico, el tamaño real de los datos y el plan de facturación de CloudFront que se aplicará a la distribución.

## Supuestos para la demostración

- Un entorno: `dev`.
- Una distribución CloudFront y una Web ACL de AWS WAF.
- Una regla de límite de solicitudes y un grupo de reglas administradas de AWS.
- Menos de un millón de solicitudes durante la demostración.
- Tabla DynamoDB pequeña, en modo `PAY_PER_REQUEST`.
- Dos funciones Lambda con pocas ejecuciones.
- Archivos estáticos pequeños en S3.
- Sin dominio propio, NAT Gateway, concurrencia aprovisionada, tráfico de producción ni copias de seguridad permanentes.
- Duración prevista de pocos días; conservar los recursos más tiempo puede aumentar el gasto.

## Estimación parcial del WAF

La plantilla crea una Web ACL con una regla propia de límite de solicitudes y un grupo de reglas administradas de AWS.

Con los precios pay-as-you-go vigentes hasta el 31 de enero de 2027, el cálculo aproximado es:

- Web ACL: `$5.00` por mes.
- Regla de límite de solicitudes: `$1.00` por mes.
- Grupo de reglas administradas: `$1.00` por mes.
- Solicitudes inspeccionadas: `$0.60` por cada millón de solicitudes.

AWS prorratea las cuotas mensuales por hora. Como referencia, mantener esa Web ACL durante cinco días costaría aproximadamente `$1.15` en cuotas base, más las solicitudes inspeccionadas. Esta cifra cubre solo el WAF y no es el total de la aplicación.

AWS también ofrece un plan de precio fijo de CloudFront Free que incluye WAF y un límite mensual de uso. No se debe contar ese plan en esta estimación hasta confirmar que la distribución creada por esta plantilla realmente queda asociada a dicho plan. El plan gratuito de CloudFront y el plan gratuito de la cuenta AWS son ofertas distintas.

## Costos variables por servicio

| Servicio | Qué puede generar costo | Control aplicado |
|---|---|---|
| CloudFront | Solicitudes y transferencia de datos según el plan de distribución. | Servir solo el frontend y la API de la demostración; confirmar el plan antes de desplegar. |
| AWS WAF | Web ACL, reglas y solicitudes inspeccionadas según el método de facturación vigente. | Una sola Web ACL y reglas básicas. |
| API Gateway REST | Número de llamadas y transferencia de datos. | Sin caché provisionada; usar solo durante la demostración. |
| Lambda | Número de invocaciones, memoria y duración. | Sin concurrencia aprovisionada; funciones bajo demanda. |
| DynamoDB | Lecturas, escrituras, almacenamiento e índices secundarios. | `PAY_PER_REQUEST`; datos de prueba pequeños. |
| S3 | Almacenamiento y solicitudes al bucket. | Frontend estático pequeño y bucket privado. |
| Cognito | Usuarios activos mensuales y funciones de autenticación utilizadas. | Pocos usuarios de prueba. |
| EventBridge, Scheduler, SNS y SES | Eventos, programaciones de recordatorios y correos enviados. | Crear solo las programaciones necesarias para la demostración y enviar pocos recordatorios de prueba. |
| CloudWatch | Ingesta y almacenamiento de registros, métricas y alarmas. | Retención de registros de siete días. |
| Copias DynamoDB | Almacenamiento de cada copia durante el tiempo que se conserva. | Crear una copia manual solo cuando sea necesaria y eliminar las de prueba que ya no se requieran. |

Algunas cuentas pueden tener cuotas gratuitas o créditos aplicables a ciertos servicios. La elegibilidad depende del estado y antigüedad de la cuenta; no se asume que todos los servicios de este proyecto tendrán costo cero.

## Créditos y presupuesto

Los créditos AWS se aplican a la cuenta, no se reservan automáticamente para un proyecto. El consumo de `workshops-dev` puede reducir el crédito disponible para otros proyectos de la misma cuenta.

Los recursos de la plantilla incluyen etiquetas `Project=Workshops` y `Env=dev` donde el servicio admite etiquetas. Para ver costos por proyecto, activa `Project` como etiqueta de asignación de costos en Billing and Cost Management. Las etiquetas pueden tardar en aparecer y activarse; los reportes no necesariamente mostrarán de inmediato el uso reciente. Algunos recursos o cargos podrían no quedar asociados a esa etiqueta.

Un presupuesto con alertas sirve para monitorear el gasto; no impide por sí mismo que los servicios sigan funcionando ni garantiza un límite de facturación. Como la cuenta se comparte con otro proyecto, un presupuesto sin filtro también reflejará costos de ese otro uso.

## Cómo reducir el gasto

- Desplegar el entorno `dev` solo cuando el código esté listo para probarse.
- Evitar crear un segundo entorno `prod` para la demostración.
- Mantener DynamoDB en `PAY_PER_REQUEST`.
- No habilitar VPC, NAT Gateway, cachés provisionadas ni concurrencia aprovisionada para esta versión.
- Mantener la retención de CloudWatch en siete días.
- No crear copias repetidas de DynamoDB ni conservar copias de prueba sin necesidad.
- Después de la presentación y de guardar evidencias y datos necesarios, eliminar los recursos del proyecto si ya no deben permanecer activos. No eliminar la pila mientras se necesite mantener la aplicación disponible.

## Revisión antes de desplegar

Antes del primer `sam deploy`:

1. Revisar AWS Billing and Cost Management y el saldo/fecha de expiración de los créditos.
2. Confirmar el plan de facturación aplicable a la distribución CloudFront y al WAF de la plantilla.
3. Consultar precios vigentes en las páginas oficiales y, si hace falta, calcular la arquitectura en AWS Pricing Calculator.
4. Acordar cuánto tiempo se mantendrá desplegada la aplicación.
5. Revisar el costo real después del despliegue en Cost Explorer o Billing and Cost Management.

## Fuentes oficiales

- AWS WAF Pricing: https://aws.amazon.com/waf/pricing/
- Amazon CloudFront Pricing: https://aws.amazon.com/cloudfront/pricing/
- Amazon API Gateway Pricing: https://aws.amazon.com/api-gateway/pricing/
- Amazon DynamoDB Pricing: https://aws.amazon.com/dynamodb/pricing/
- AWS Free Tier FAQ: https://aws.amazon.com/free/free-tier-faqs/
- Activar etiquetas de asignación de costos: https://docs.aws.amazon.com/us_en/awsaccountbilling/latest/aboutv2/activating-tags.html
- AWS Pricing Calculator: https://calculator.aws/
