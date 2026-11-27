# MP-INT-02 — Backlog de observaciones y diagnóstico BL-01

**Fecha:** 27 de noviembre de 2026. **Base inspeccionada:** `integracion/cierre-local-2026-11-26` en `004c1c9750cf8338a28bb46e316cbefd8f1b4dd3`, árbol limpio antes de crear este archivo. **Alcance de esta intervención:** registro de OBS-01 a OBS-34 y diagnóstico de OBS-01, OBS-12, OBS-22 y OBS-30. No se modificó la aplicación, la configuración ni los datos; no se ejecutaron pruebas.

La evidencia **M** procede del recorrido manual comunicado por el promotor; **C**, de código o consulta de sólo lectura; **D**, de decisiones o reportes existentes. «Registrada» significa que no se ha investigado en esta actividad. Ningún estado implica aceptación integral.

| ID | Bloque / prioridad | Clasificación | Descripción y evidencia disponible | Estado |
| --- | --- | --- | --- | --- |
| OBS-01 | BL-01 / P0 | Defecto de representación confirmado | Contador heredado 0 frente a tres descargas completadas; M, C | **Aceptación funcional específica del promotor en 115cc36; sujeta a regresión integral** |
| OBS-02 | BL-02 / P1 | Riesgo de conciliación pendiente | Pago TEST anterior en revisión por `capture_method`; D | Registrada |
| OBS-03 | BL-06 / P3 | Aclaración documental | `git diff 5507059..004c1c9`: sólo reporte y plan; D y Git | **Aclarada documentalmente**; 224 pruebas no repetidas |
| OBS-04 | BL-05 / P2 | Aceptación pendiente | Seis E2E parciales del reporte; D y M para descargas | Registrada |
| OBS-05 | BL-06 / P3 | Actividad futura | Transición de datos históricos original → integrado; D | Registrada, no autorizada |
| OBS-06 | BL-06 / P3 | Mejora documental | Homologación futura del plan sin borrar historia; D | Registrada |
| OBS-07 | BL-05 / P2 | Mejora visual | Identidad del backoffice; M | Registrada |
| OBS-08 | BL-05 / P2 | Mejora operativa | Idioma mixto en Admin; M | Registrada |
| OBS-09 | BL-04 / P2 | Mejora operativa | Agrupación de módulos del Admin; M | Registrada |
| OBS-10 | BL-03 / P1 | Mejora de experiencia | Recuperación poco visible en tienda; M | Registrada |
| OBS-11 | BL-03 / P1 | Riesgo pendiente de verificar | Imágenes ausentes en catálogo sintético; M | Registrada |
| OBS-12 | BL-01 / P0 | Defecto de experiencia y riesgo de identidad confirmados | Doble captura observada en la versión operativa; M, C | **Implementación parcial BL-01B.2 en laboratorio**; aceptación pública pendiente |
| OBS-13 | BL-03 / P1 | Mejora de experiencia | Explicación de pago y entrega; M | Registrada |
| OBS-14 | BL-03 / P1 | Mejora visual | Jerarquía de ficha, precio y CTA; M | Registrada |
| OBS-15 | BL-02 / P1 | Mejora de coherencia | URL `estado=pendiente` tras confirmación; M | Registrada |
| OBS-16 | BL-03 / P1 | Mejora de experiencia | UUID completo como referencia comercial; M | Registrada |
| OBS-17 | BL-03 / P1 | Mejora de experiencia | Resumen de confirmación; M | Registrada |
| OBS-18 | BL-03 / P1 | Mejora de experiencia | Información en página privada de entrega; M | Registrada |
| OBS-19 | BL-03 / P1 | Mejora de comunicación | Correos inicial y de recuperación similares; M | Registrada |
| OBS-20 | BL-03 / P1 | Mejora de experiencia | Confirmación de solicitud de recuperación; M | Registrada |
| OBS-21 | BL-03 / P1 | Mejora de experiencia | Explicación del límite agotado; M | Registrada |
| OBS-22 | BL-01 / P0 | Conducta confirmada; política pendiente | Se reemite enlace con cuota agotada, sin reponerla; M, C | Decisiones D-BL01-05/06 aprobadas; BL-01C sin iniciar |
| OBS-23 | BL-04 / P2 | Mejora operativa | Importe en unidades menores en Admin; M | Registrada |
| OBS-24 | BL-04 / P2 | Mejora operativa | Visibilidad TEST/LIVE en Admin; M | Registrada |
| OBS-25 | BL-02 / P1 | Riesgo pendiente de verificar | Ciclo de pedidos abandonados o inciertos; M | Registrada |
| OBS-26 | BL-05 / P2 | Mejora operativa | Identificadores `Order object`; M | Registrada |
| OBS-27 | BL-04 / P2 | Mejora operativa | Agrupación del detalle de pedido; M | Registrada |
| OBS-28 | BL-04 / P2 | Mejora operativa | Navegación entre registros relacionados; M | Registrada |
| OBS-29 | BL-02 / P1 | Riesgo operativo pendiente | Gestión de excepciones financieras sin autoridad web; M | Registrada |
| OBS-30 | BL-01 / P0 | Mejora de representación confirmada | `ACTIVE` persistido con cuota agotada; M, C | **Aceptación funcional específica del promotor en 115cc36; sujeta a regresión integral** |
| OBS-31 | BL-04 / P2 | Mejora operativa | Historial administrativo de descargas; M | Registrada |
| OBS-32 | BL-04 / P2 | Mejora operativa | Historial administrativo de recuperación; M | Registrada |
| OBS-33 | BL-04 / P2 | Riesgo de clasificación pendiente | `unsupported_event` figura pendiente; M | Registrada |
| OBS-34 | BL-02 / P1 | Riesgo de vinculación pendiente | Eventos `unknown_session`; M | Registrada |

**Relaciones sin fusionar IDs:** OBS-01/OBS-30/OBS-21 tratan el mismo saldo desde datos, Admin y comunicación pública; OBS-12/OBS-19/OBS-22 dependen de la identidad y la política de recuperación; OBS-02/OBS-29/OBS-34 comparten la operación de excepciones financieras; OBS-23/OBS-26/OBS-27/OBS-28/OBS-31 tratan legibilidad y navegación del Admin. Son dependencias de planificación, no diagnósticos de los otros bloques. Las actividades adicionales de aceptación enumeradas por el promotor se mantienen fuera de los 34 IDs.

## Evidencia puntual de BL-01

Consulta de sólo lectura en la base `mpint02integration`: `Order` 12 = `paid`, con correo presente; `DeliveryEntitlement` 2 = `active`, límite 3, `successful_downloads=0`; su único `DeliveryAccess` registra **3** `DeliveryDownloadAttempt.COMPLETED` y generación de token **3**. El vencimiento almacenado es 2026-12-11 00:27:29 UTC (10 de diciembre, 18:27:29 en Ciudad de México). No se consultó ni guardó el correo, el token o el enlace privado.

### OBS-01 — Contador heredado

- **Causa acreditada.** `DeliveryEntitlement.successful_downloads` nace en cero (`store/models.py:611-612`), y su `save()` y el trigger PostgreSQL B-02B bloquean actualizaciones (`store/models.py:666-674`; `store/migrations/0006_b02b_entitlement_guards.py:19-24`). La entrega posterior almacena cada intento y lo marca `COMPLETED` sólo al terminar el stream (`store/delivery_services.py:101-140`). El Admin lista una cuenta derivada (`store/admin.py:152-160`), mientras el detalle muestra también el campo heredado del modelo. La decisión histórica B-02B anticipaba usar el contador, pero se redactó antes de implementar B-05.
- **Inventario de consumidores.** En el árbol inspeccionado, el campo heredado aparece en modelo, restricciones, migraciones 0005/0006/0016, pruebas estructurales `store/test_entitlements.py`, detalle genérico del Admin y decisión B-02B; **no** se usa para autorizar descargas. `DeliveryDownloadAttempt` alimenta `completed_count()` (`store/delivery_services.py:81-83`), el límite con reservas (`:101-113`), el saldo público (`store/views.py:107-114`), la columna del Admin (`store/admin.py:157-160`) y pruebas de descarga/concurrencia (`store/test_financial_confirmation.py:112-182`). Su acceso es uno a uno con el derecho (`store/models.py:680-681`).
- **Impacto.** Público y servidor aplican el límite de tres desde intentos completados más reservas activas; el riesgo actual acreditado es interpretación administrativa errónea. Un consumidor futuro del contador heredado sí podría conceder acceso indebidamente. No hay evidencia de otro consumidor actual.
- **Alternativas.** (A) Actualizar el campo físico: exigiría cambiar guardas, semántica y migrar historia; no recomendable para este defecto visual. (B) Ocultarlo o rotularlo como legado en Admin y mostrar cuenta/saldo derivados de intentos; conserva auditoría e historia.
- **Recomendación.** B: tomar `DeliveryDownloadAttempt.COMPLETED` como fuente autoritativa del consumo, mostrar completadas y restantes derivadas en detalle y lista, sin tocar `successful_downloads` ni derechos históricos. Documentar que B-02B describe la fase anterior. Archivos previstos: `store/admin.py` y pruebas focalizadas de Admin; eventualmente texto aclaratorio en documentación vigente. **Migración:** no.
- **Prueba y riesgo.** Probar detalle/lista con 0, 1 y 3 intentos completados, un intento interrumpido y una reserva activa; confirmar rechazo de cuarta descarga en servidor. Riesgo bajo para la lógica, moderado de consultas N+1 en listados si no se anota el conteo. **Aceptación manual:** mismo saldo en Admin y página privada; el campo heredado no induce a error y una cuarta descarga se rechaza.

### OBS-12 — Correo capturado dos veces

- **Causa acreditada.** La ficha exige `email` (`templates/store/detail.html:24`); la vista lo normaliza y lo fija en sesión y `Order.buyer_email` **antes** de Checkout (`store/views.py:21-22,43-75`). Rechaza un segundo POST de la misma intención con otro correo. `CheckoutRequest` conserva huella de parámetros e identidad de sesión, pero no un correo (`store/models.py:374-403`). El adaptador crea la sesión Stripe sin `customer_email` (`store/stripe_test_provider.py:225-251`); Checkout vuelve a pedirlo. La normalización de Session y la conciliación verifican cuenta, importe y orden, pero no leen ni comparan `customer_details.email` (`store/stripe_test_provider.py:163-210`; `store/financial_services.py:37-85`). La entrega toma el correo de la orden (`store/delivery_services.py:34-57`). B-03B establece que el correo se obtendría en Checkout.
- **Comportamiento ante diferencia.** No hay rechazo ni conciliación de ambos correos en el código inspeccionado. El correo de entrega y recuperación se asocia al **correo previo de la ficha**, aun si el pagador introduce otro en Stripe. La existencia de una compra real con correos distintos no fue probada; el comportamiento es inferencia directa de las rutas de datos. Riesgo de entrega a dirección equivocada y de soporte/privacidad; no se identificó un riesgo de doble cobro causado por el correo porque la intención, el intento y la solicitud mantienen sus claves propias.
- **Alternativas.** (A) Mantener captura previa, pasarla a Stripe para precarga y verificar coincidencia antes de entregar: cambio menor de interfaz, pero conserva dos puntos de captura y se aparta de la regla B-03B; debe comprobarse si Stripe permite editarla. (B) Capturar sólo en Stripe y obtener el correo verificado de la Session después del pago: respeta B-03B y elimina la doble captura; exige coordinar el momento de fijar `Order.buyer_email`, la concesión atómica y el correo. (C) Mantener ambos y bloquear entregas ante discrepancia: reduce el riesgo, pero no elimina la fricción.
- **Recomendación condicionada.** Adoptar B como diseño objetivo por concordancia con B-03B; antes de implementarlo, aprobar la autoridad del correo devuelto por Stripe y definir qué hacer con Session sin correo o con discrepancia (revisión sin entrega automática). No cambiar la confirmación financiera autoritativa ni permitir que el retorno fije identidad. Archivos previstos: `templates/store/detail.html`, `store/views.py`, `store/checkout_services.py`, `store/stripe_test_provider.py`, `store/financial_services.py`, `store/delivery_services.py` y pruebas de contrato/idempotencia. **Migración:** no necesariamente; el modelo permite `buyer_email` vacío, pero cualquier nueva evidencia persistida de discrepancia requeriría diseño/migración explícitos.
- **Prueba y riesgo.** Focalizar correo coincidente, distinto, ausente, reintento idéntico, doble POST, webhook repetido y error de proveedor; confirmar que no hay entrega a correo no acreditado y que un pago observado permanece trazable. Riesgo de regresión **alto** por la frontera entre identidad, confirmación y entrega. **Aceptación manual:** una sola captura de correo en Checkout TEST, entrega a la dirección acreditada y caso de discrepancia sin liberación incorrecta.

### OBS-22 — Reemisión con cuota agotada

- **Causa acreditada.** `recover_email()` registra la solicitud y aplica límites de tres por huella de correo y diez por origen en una hora, con bloqueo PostgreSQL (`store/delivery_services.py:143-166`). Después elige el `DeliveryAccess` más reciente cuyo derecho esté `ACTIVE` y no vencido (`:168-170`), **sin comprobar descargas restantes**; rota la generación y envía otro enlace (`:173-182`). La respuesta web es genérica (`store/views.py:134-141`). La recuperación no crea otro derecho ni modifica el límite; así lo observó el promotor.
- **Impacto.** Correo inútil, expectativa equivocada y carga de soporte. Además, para un comprador con varios productos, el filtro actual elige **un solo acceso, el más reciente**; si está agotado, puede omitir otro aún descargable. No se probó manualmente ese caso múltiple. Sin impacto financiero acreditado: la cuarta descarga sigue bloqueada por `begin_download()`.
- **Alternativas.** (A) Conservar el envío y aclarar la cuota; mínimo cambio, correo inútil persiste. (B) Omitir envío cuando no haya derecho descargable y escoger entre los disponibles; mantiene respuesta pública genérica. (C) Enviar resumen de todos los productos elegibles; requiere política de privacidad y diseño de correo.
- **Recomendación.** B, sujeta a decisión sobre múltiples productos: filtrar por derecho vigente y cuota derivada de intentos completados, conservar límites y respuesta idéntica para cualquier correo, y evitar rotar token cuando no vaya a emitirse acceso. Considerar reservas activas al prometer disponibilidad. Archivos previstos: `store/delivery_services.py` y pruebas focalizadas de recuperación; posible texto transaccional después de la decisión. **Migración:** no.
- **Prueba y riesgo.** Probar cuota 0/3, 3/3, derecho vencido, suspendido, dos productos con uno agotado, concurrencia y límite de frecuencia; no debe revelarse si el correo existe. Riesgo moderado: un filtrado erróneo podría negar acceso legítimo. **Aceptación manual:** derecho agotado no genera correo ni nuevo token, respuesta pública indistinguible; derecho disponible sí recupera acceso sin restablecer cuota.

### OBS-30 — `ACTIVE` con saldo cero

- **Causa acreditada.** `DeliveryEntitlement.status` sólo persiste `active`, `suspended` y `revoked` (`store/models.py:590-615`); B-02B define agotamiento y vencimiento como condiciones **derivadas**, no estados persistidos. El derecho 2 continúa `active` con tres intentos `COMPLETED`; `begin_download()` rechaza la cuarta reserva (`store/delivery_services.py:101-113`). `resolve_access()` rechaza estado no activo o vencimiento, pero permite abrir la página con saldo cero (`:67-78`; `store/views.py:107-114`).
- **Impacto.** No hay contradicción transaccional: `ACTIVE` describe la situación administrativa del derecho; cuota agotada describe disponibilidad. El listado puede inducir a una conclusión operativa incorrecta. No se observó entrega adicional.
- **Alternativas.** (A) Añadir estados persistidos `agotado`/`vencido`: exige transiciones, guardas y tareas temporales; innecesario. (B) Mostrar junto al estado una disponibilidad derivada, por ejemplo «descargable», «agotada», «vencida» o «no utilizable por estado»; no altera el derecho. La integridad/lectura del archivo sigue verificándose al descargar, por lo que el indicador barato no garantiza por sí mismo disponibilidad física.
- **Recomendación.** B, reutilizando el mismo conteo de OBS-01 en Admin y dejando `status=ACTIVE`. Archivos previstos: `store/admin.py`, quizá una función compartida de presentación en `store/delivery_services.py`, y pruebas focalizadas. **Migración:** no.
- **Prueba y riesgo.** Probar los bordes exactos de vencimiento, cuota 0/3 y 3/3, estado no activo y archivo ausente; distinguir «aparentemente descargable» de verificación efectiva del archivo. Riesgo bajo si es sólo presentación; mayor si se reutiliza el indicador como autorización. **Aceptación manual:** el Admin muestra «Activo» y, por separado, «Agotada» para el derecho 2, sin cambiar sus datos ni permitir cuarta descarga.

## Decisiones necesarias antes de implementar

1. **OBS-12:** D-BL01-03 y D-BL01-04 aprobadas; el diseño de BL-01B detalla su efecto en B-03D y las decisiones técnicas restantes. Implementación no autorizada todavía.
2. **OBS-22:** D-BL01-05 y D-BL01-06 aprobadas; se registran para BL-01C, sin diseño ni implementación en esta actividad.
3. **OBS-01/OBS-30:** autorizado en BL-01A; la presentación derivada se implementó en Admin, manteniendo intacto el contador heredado y el estado persistido. Aceptación funcional específica comunicada por el promotor en `115cc36`; regresión integral pendiente.

La mención operativa de Stripe CLI del 27 de noviembre (`stripe listen --all-snapshot --forward-to http://127.0.0.1:8777/tienda/stripe/webhook/`) queda registrada aquí para una actualización futura del procedimiento; no se cambió el arranque ni el contrato de recepción en esta actividad.

## Decisiones del promotor — BL-01B y BL-01C

- **D-BL01-03 (aprobada):** en nuevas compras, el correo se captura únicamente en Stripe Checkout.
- **D-BL01-04 (aprobada):** conservar la evidencia del pago y detener la entrega automática si el correo de Checkout es inválido, inconsistente o inexistente.
- **D-BL01-05 (aprobada; reservada para BL-01C):** no emitir nuevos enlaces para derechos agotados.
- **D-BL01-06 (aprobada; reservada para BL-01C):** una solicitud de recuperación debe abarcar todos los productos elegibles del comprador y producir un correo con accesos individuales.
- **D-BL01-07 (aprobada):** evidencia de identidad independiente de `FinancialVerification` y confirmación atómica B-03D.
- **D-BL01-08 (aprobada):** proteger la identidad de entrega en `Order` y `DeliveryAccess`, además de la evidencia.
- **D-BL01-09 (aprobada):** pagos con incidencia permanecen en revisión, sin nueva concesión ni nuevo cobro para la misma intención.
- **D-BL01-10 (aprobada):** desarrollar y probar la migración sólo en un laboratorio aislado; no aplicarla a la base integrada operativa.
- **D-BL01-11 (aprobada):** diferir la resolución administrativa auditada de contradicciones a BL-02; sin liberación arbitraria.
- **D-BL01-12 (aprobada):** minimizar datos personales y accesos; la política definitiva de retención es condición previa a producción.

La aceptación específica comunicada por el promotor para OBS-01 y OBS-30 corresponde a la versión `115cc365f3fc8492d0509e5d50f87ccd458a8e2b` y no equivale a aceptación integral ni de producción. OBS-12 permanece en implementación parcial; OBS-22 no se interviene todavía.

BL-01B.1 implementa únicamente persistencia, migración y guardas en `codex/bl01b1-identity-evidence`, proyecto Docker `mpbl01b1lab`. OBS-12 queda parcial: la ficha, el adaptador Stripe TEST y el conciliador operativo todavía no incorporan la nueva identidad. BL-01C continúa sin iniciar.

**Revisión independiente de BL-01B.1:** se reprodujo que dos verificaciones de una misma operación con correos distintos podían eludir el control inicial ligado sólo a `verification_id` y conceder un derecho. La migración `0020` del laboratorio se corrigió para correlacionar orden, intento, cuenta, entorno, Session y PaymentIntent. Las pruebas PostgreSQL comprueban bloqueo previo, misma identidad permitida y contradicción posterior sin revocación. Se precisaron las excepciones esperadas en las pruebas. BL-01B.2 debe eliminar el auxiliar de inserción manual de identidad de las fixtures al integrar la obtención real del adaptador. El rol financiero consulta el código de resultado mediante `store_bl01_identity_result(uuid)` sin acceso directo a la tabla; web y `PUBLIC` permanecen excluidos. El aprovisionamiento repetido de roles conservó los permisos. **Riesgo residual para evaluación posterior:** el rol web tiene escritura ordinaria sobre `DeliveryDownloadAttempt`, con posible impacto sobre la integridad del consumo de descargas; no se modificó ese componente. OBS-12 sigue en implementación parcial, sin aceptación funcional.

**BL-01B.2, sólo laboratorio:** la ficha y el POST de compra ya no solicitan correo; una intención previa ligada a sesión y producto aporta claves transaccionales estables. El adaptador y conciliador toman la dirección sólo de `customer_details.email` de la Session autenticada, registran evidencia durable antes de B-03D y retienen la entrega ante ausencia, invalidez, contradicción o discrepancia histórica. El servicio rechaza otro Checkout para una intención con pago observado. El auxiliar `reconcile()` ya no inserta evidencia manual. La vista pública diferencia pago observado con entrega retenida. OBS-12 continúa **en implementación parcial**, pendiente de BL-01B.3 y aceptación manual; se mantiene el riesgo residual de escritura web sobre `DeliveryDownloadAttempt` para evaluación de seguridad antes de producción.

**Revisión RI-01 a RI-04, sólo laboratorio:** reproducidos el reinicio incorrecto de compras concluidas y sesiones abiertas, la pérdida de una observación en una carrera aplicada, la discrepancia histórica clasificada como válida y la aceptación de formatos de correo inválidos. Corregidos con bloqueo de orden y distinción de estados terminales para reinicio; registro de la identidad antes del retorno idempotente y resultado de conflicto a nivel de operación; comparación de correo histórico normalizado; y validación conservadora homogénea en Python y SQL. Se probó el doble POST HTTP con sesión y CSRF, y que una Session abierta sin pago no deja evidencia de identidad. RI-01 a RI-04 quedan implementados en laboratorio, pendientes de revisión y regresión; OBS-12 continúa parcial. Riesgos pendientes: conciliación operativa de sesiones inciertas, política de direcciones internacionales y permisos de `DeliveryDownloadAttempt` antes de producción.

**BL-01B.3, sólo laboratorio:** se amplió la prueba de migración `0019→0020` con pedidos pagado y pendiente, verificación, auditoría, derecho, acceso, descarga completada, snapshots, cuota y vigencia; aprobaron tres pruebas focalizadas, incluidas las guardas de reversión ante nueva orden o evidencia. El aprovisionamiento real mantuvo la separación de permisos web/finanzas/PUBLIC. Una única ejecución integral descubrió 262 pruebas e instaló `0020` en la base aislada, pero su resumen final no quedó recuperable; aprobadas, fallidas y omitidas **no acreditadas**. No se repitió. `manage.py check`, `makemigrations --check --dry-run` y `git diff --check` terminaron sin incidencias. El diseño recoge el procedimiento de integración, reversión y aceptación manual. **OBS-12 sigue en implementación parcial y sin aceptación**; la activación operativa requiere autorización posterior y evidencia completa de regresión. Se mantienen los riesgos de sesiones inciertas, direcciones internacionales/entrecomilladas, escritura web sobre `DeliveryDownloadAttempt`, resolución administrativa de contradicciones y retención de datos personales.

## Seguimiento BL-01A — OBS-01 y OBS-30

La lista y el detalle de `DeliveryEntitlement` muestran el límite original, las descargas completadas desde `DeliveryDownloadAttempt.COMPLETED`, las restantes y la disponibilidad derivada. El estado persistido y `successful_downloads` se conservaron; el campo heredado ya no se presenta como contador operativo. Las reservas activas se incluyen para indicar cuándo no puede iniciarse otra descarga. El listado agrega los conteos en una consulta y no hace consultas adicionales por fila para estos indicadores.

Dos pruebas focalizadas PostgreSQL aprobaron: presentación y restricciones de Admin; entrega, recuperación, límite y expiración controlada. `manage.py check` no encontró problemas y `makemigrations --check --dry-run` no detectó cambios de modelo. La consulta de solo lectura del derecho 2 de la orden 12 confirmó `active`, límite 3, completadas 3, restantes 0 y disponibilidad «Agotada», con `successful_downloads=0` conservado. La aceptación manual del promotor sigue pendiente.
