# MP-INT-02 — Versión candidata integrada en entorno aislado

**Fecha:** 26 de noviembre de 2026. **Estado:** verificación técnica; pendiente la aceptación manual del promotor. Esta rama no se ha fusionado ni enviado al remoto. La base operativa y sus servicios en 8767/8768 no recibieron migraciones ni se detuvieron.

## Accesos y arranque

| Servicio | Acceso local |
| --- | --- |
| Portal integrado | http://127.0.0.1:8777/ |
| Django Admin OTP | http://127.0.0.1:8777/backoffice/ |
| Tienda | http://127.0.0.1:8777/tienda/ |
| Buzón Mailpit | http://127.0.0.1:8778/ |

Desde este worktree, `powershell -NoProfile -ExecutionPolicy Bypass -File .\start-local.ps1` inicia y comprueba los servicios. La opción `-ApplyReviewedMigrations` se reserva a una migración previamente revisada; el arranque ordinario solo exige que ya estén aplicadas. El script detecta si existe un listener Stripe CLI para `http://127.0.0.1:8777/tienda/stripe/webhook/`, pero no lo inicia ni administra. El 26 de noviembre se detuvieron **solo** los cuatro servicios aislados y el script los volvió a levantar; respondió HTTP 200 en portal y Mailpit y quedó activo el conciliador. Los contenedores y volúmenes conservaron el pedido TEST y los mensajes.

El usuario administrador activo y su dispositivo TOTP confirmado se trasladaron desde el entorno operativo mediante una transferencia en memoria y una lectura de origen sin modificaciones. Se verificó 1 administrador activo y 1 dispositivo confirmado en la base aislada. El promotor inició sesión en el Admin integrado con sus credenciales y TOTP habituales, sin comunicarlos al agente. Desde esa sesión se crearon un artículo, un video y un producto digital nuevos. El archivo PDF sintético se cargó manualmente desde el formulario, por una limitación de la extensión de automatización de Chrome; el listado confirmó «Versión privada 2 verificada y seleccionada».

## Identificación y límites de la versión

- Rama: `integracion/cierre-local-2026-11-26`, basada en `origin/main` `cbe51c0`.
- Commits de integración: `6e026fd`, `bc0a219`, `1aa1376`, `eb1b2ba`, `5507059`, `3d701f9`, `4c8f484`. La última suite completa probó el código de `5507059`; los commits posteriores documentaron y comprobaron recorridos de navegador sin cambiar la lógica de aplicación. La base aislada contiene la importación del administrador/OTP y datos sintéticos.
- Proyecto Docker: `mpint02integration`; PostgreSQL, Mailpit, medios y archivos privados en volúmenes exclusivos. La configuración sensible reside únicamente en `.env.docker` ignorado por Git.
- Dependencias: Python 3.12, Django 5.2.18, PostgreSQL 16, Mailpit 1.27 y Stripe SDK definido en `requirements.txt`.
- Migraciones aplicadas **solo** a la base aislada: cadena remota `store` 0001–0016 y nuevas 0017–0019. `makemigrations --check --dry-run`: sin cambios detectados. No se ejecutó ninguna migración integrada sobre la base operativa.
- Datos sintéticos: dos productos digitales de 20.00 MXN publicados, con archivo privado y Price TEST; el segundo se creó, configuró y preparó para venta exclusivamente desde Django Admin. Hay órdenes de exploración y un pedido TEST confirmado del primer producto. El Checkout del segundo producto se abrió en Stripe TEST y se canceló sin pago ni derecho de entrega. Los pedidos previos con resultado incierto o en revisión se conservaron por trazabilidad. Un pago TEST previo quedó en revisión porque Stripe había usado `automatic_async`, incompatible con la regla B-03D `capture_method=automatic`. El nuevo Checkout solicita `automatic` explícitamente. No se infirió ni concedió un derecho sobre el pedido en revisión.

## Reutilización y conciliación por componente

| Componente | Reutilizado / adaptado / nuevo | Evidencia |
| --- | --- | --- |
| Portal, Home, Check, calculadora, recurso, Inflación Copilot | Se conservó la base remota y se adaptaron plantillas locales; Inflación Copilot sigue siendo enlace externo | Navegación, cálculo 20 unidades para 1,000/100/50 MXN, Check completo con PDF y plantilla Excel desde navegador |
| Artículos y videos | Se conservó el modelo y Admin; se adaptó la experiencia local y se añadió catálogo completo de videos publicados | «Artículo sintético de integración» y «Video sintético de integración» creados y publicados desde Admin; artículo abierto y video listado con enlace de YouTube en el portal. No se verificó la reproducción externa de YouTube |
| Productos | Se conservó `DigitalProduct`; se adaptó el formulario Admin para cargar un archivo privado y seleccionar versión; se añadió sincronización TEST idempotente de Product y Price | «Producto nuevo desde Admin TEST» creado con PDF privado desde Admin; acción «Preparar venta y precio Stripe TEST» ejecutada; catálogo y ficha públicos con 20.00 MXN y botón de compra; sesión Checkout TEST abierta sin alta manual en Stripe |
| Identidad de archivo | Se conservaron `ProductFileVersion`, snapshots de orden y guardas; se añadió carga privada local y nombre de descarga | Descarga de la versión fotografiada; prueba de identidad y hash; migraciones 0017–0019 |
| Checkout | Se conservan `Order`, `PaymentAttempt`, `CheckoutRequest` y adaptador TEST; se añadieron formulario y retorno público | Stripe Checkout TEST real en navegador; POST repetido conserva intención y estado incierto; compra nueva requiere acción explícita |
| Webhook y confirmación | Se conservan recepción firmada, `FinancialVerification`, función SQL B-03D y rol financiero separado; nuevo trabajador TEST aislado | Evento firmado `checkout.session.completed` aplicado, verificación `applied`, pedido `paid`, derecho único y `paid_at` tomado del evento financiero |
| Entrega y recuperación | Se conserva `DeliveryEntitlement`; nuevos `DeliveryAccess`, intentos y solicitudes; correo SMTP a Mailpit | Enlace privado, descarga, contador 3→2, token anterior revocado, dos correos vistos en navegador |
| Seguridad e infraestructura | Roles PostgreSQL web y financiero distintos, Mailpit local, volúmenes independientes y arranque guardado | Rol web sin membresía financiera; 224 pruebas PostgreSQL; reinicio desde servicios detenidos |

El campo heredado `DeliveryEntitlement.successful_downloads` permanece en cero porque la guarda B-02B prohíbe actualizar derechos. El conteo operativo se lleva en `DeliveryDownloadAttempt` y es el que muestra el Admin. Es una divergencia de representación pendiente de decisión para una migración futura; no altera el límite aplicado en la versión candidata.

## Pruebas y evidencia transaccional

Comando de la última suite completa:

```powershell
docker compose -p mpint02integration --env-file .env.docker --profile maintenance run --rm -e CHECKOUT_RETURN_ORIGIN=https://example.invalid maintenance python manage.py test --noinput -v 1
```

Resultado: **224 pruebas encontradas, 224 ejecutadas, 224 correctas**, PostgreSQL de prueba independiente; `Ran 224 tests in 90.246s`, `OK`. La referencia limpia remota fue 218/218; se añadieron casos de sincronización, adaptador, entrega, expiración y concurrencia. Las 195 de `019bcc5` y las 136 del cierre local pertenecen a árboles y conjuntos distintos; su conciliación histórica detallada permanece en el diagnóstico MP-INT-02. No se reconstruyó la ejecución documental intermedia de 210.

Pruebas focalizadas posteriores: 14/14 del adaptador Stripe TEST; 1/1 de entrega con tiempo controlado; 2/2 de concurrencia PostgreSQL. Se comprobaron seis reservas simultáneas con solo tres aceptadas y seis recuperaciones simultáneas con solo tres aceptadas. La prueba de tiempo controlado cubre acceso expirado y corte de un stream cuya fecha de expiración ocurre después de iniciar la descarga. La suite existente cubre firma inválida, duplicados, contradicciones, importes, cuenta, rol web sin autoridad financiera, reversión atómica y conciliación repetida.

En el navegador: Checkout TEST auténtico con tarjeta oficial de prueba y 20.00 MXN; retorno inicialmente pendiente; luego pedido pagado por conciliación. La evidencia SQL aislada mostró `FinancialVerification.applied`, webhook asociado `applied`, un `DeliveryEntitlement`, fuente temporal `stripe_pi_succeeded_event_created` e igualdad de `Order.paid_at` con la fecha verificada. Mailpit mostró confirmación y recuperación; el archivo privado se descargó; el enlace anterior fue rechazado. La descarga falló una vez por `SELECT FOR UPDATE` sobre la tabla protegida; se restringió el bloqueo a `DeliveryAccess` y se volvió a ejecutar con éxito. El SMTP falló inicialmente porque `EMAIL_HOST`/`EMAIL_PORT` no se leían desde la configuración local; se corrigió y el trabajador reintentó sin repetir el pago.

Posteriormente, el Admin OTP permitió dar de alta y publicar artículo, video y producto nuevos. El artículo apareció en `/blog/` y se abrió su página individual; el video apareció en el catálogo público con descripción y enlace YouTube. El producto mostró «Preparado para Checkout TEST» después de la acción administrativa, apareció en `/tienda/` y abrió una sesión de Stripe Checkout TEST por 20.00 MXN. Se canceló esa sesión: el retorno mostró «No se ha confirmado el pago», el pedido permaneció «En espera de pago» y no se atribuye a ese producto una compra pagada ni una entrega. Desde Django Admin se consultaron pedidos, verificaciones financieras, derechos de entrega, accesos, intentos de descarga, solicitudes de recuperación, intentos de pago, eventos, solicitudes Checkout, diagnósticos, orientación, leads y contactos. Las listas cargaron sin error; la verificación no incluyó la edición de registros financieros, prohibida por los permisos del Admin. En ancho reducido, Chrome reportó `innerWidth=433` y `scrollWidth=416`; la captura visual falló por tiempo de espera y no se acreditó un viewport efectivo de 390 px.

## Matriz E2E técnica

`VT` = verificado técnicamente; `PV` = parcialmente verificado; `NE` = no ejecutado. Ningún estado implica aceptación del promotor.

| ID | Estado | Método y evidencia; límite o validación manual pendiente |
| --- | --- | --- |
| 01 | PV | Home, menú, secciones principales, pie y breadcrumbs en navegador; falta barrido de todos los enlaces |
| 02 | VT | Artículo nuevo creado y publicado desde Django Admin OTP en Chrome |
| 03 | VT | El artículo nuevo apareció en `/blog/` y se abrió su página individual |
| 04 | VT | Video YouTube nuevo creado y publicado desde Django Admin OTP en Chrome |
| 05 | PV | El video nuevo apareció en catálogo público con descripción y enlace; reproducción externa no verificada |
| 06 | VT | Producto nuevo creado en Admin con PDF privado; versión verificada y acción de sincronización Product/Price Stripe TEST ejecutada sin alta manual en Stripe |
| 07 | VT | Producto nuevo visible en catálogo y ficha públicos con 20.00 MXN y botón Checkout TEST |
| 08 | VT | Formulario de compra y creación de sesión Stripe TEST desde navegador, repetido con producto nuevo de Admin |
| 09 | VT | Pago simulado en Stripe Checkout TEST desde navegador; ningún cargo LIVE |
| 10 | VT | Listener a 8777, webhook firmado vinculado y estado `applied` verificado en PostgreSQL |
| 11 | VT | Retorno inicialmente pendiente; luego `Order.paid`, verificación financiera y derecho único |
| 12 | VT | Correo de entrega y recuperación consultados en Mailpit desde navegador |
| 13 | VT | Enlace privado abierto y archivo descargado desde navegador |
| 14 | VT | Recuperación desde formulario; correo nuevo, enlace viejo rechazado, límite conservado |
| 15 | PV | Contador 3→2 en navegador; expiración y concurrencia probadas con tiempo controlado y PostgreSQL, no por espera real de 14 días |
| 16 | VT | Cancelación desde Checkout y rechazo con tarjeta oficial TEST en navegador; ambos pedidos permanecieron sin confirmar y con cero derechos |
| 17 | PV | Duplicados de webhook y conciliación en suite; reintento de intención en navegador bloqueó duplicidad; falta repetir una confirmación real de webhook |
| 18 | VT | Ocho respuestas sintéticas, captura y resultado del Check en navegador |
| 19 | VT | Descarga PDF del informe desde navegador |
| 20 | PV | Calculadora, captación y descarga Excel desde navegador; Inflación Copilot comprobado como enlace, sin ejecutar la aplicación externa |
| 21 | VT | Sesión OTP y listados operativos de tienda, diagnósticos y leads consultados en Chrome; se observaron 1 derecho, 1 acceso, 2 intentos de descarga, 1 recuperación, 10 intentos de pago y 25 eventos. No se probó edición financiera, que está deshabilitada |
| 22 | PV | Chrome redujo el viewport a 433 px efectivos, con documento de 416 px sin desbordamiento en la página de retorno; captura visual fallida y 390 px exactos no acreditados. Repetir en móvil real |
| 23 | VT | Servicios aislados detenidos y reiniciados con `start-local.ps1`; pedido pagado y dos correos persistieron |

## Hallazgos H-01 a H-11

| Hallazgo | Estado técnico |
| --- | --- |
| H-01 | Implementación y pruebas: entrega ligada al snapshot de `ProductFileVersion`; falta sustitución manual de archivo tras compra en navegador |
| H-02 | Contratos `CheckoutRequest`/`PaymentAttempt` preservados; intención de sesión y estado `UNCERTAIN` comprobados; los pedidos inciertos quedan para revisión |
| H-03 | Confirmado con webhook TEST: B-03D aplicada por rol financiero, fecha acreditada por evento, no por retorno |
| H-04 | Cadena remota 0001–0016 más 0017–0019 en DB aislada; ensayo de restauración previo; traslado de pedidos y datos históricos al esquema nuevo aún no autorizado ni ejecutado |
| H-05 | Reservas concurrentes, stream prolongado permitido hasta una hora, interrupción y vencimiento controlado probados; no se ensayó una transferencia real de una hora |
| H-06 | Respuesta genérica, límites 3 por correo y 10 por origen/hora, bloqueo concurrente PostgreSQL y rotación de token; pruebas sintéticas |
| H-07 | Publicación pública separada de disponibilidad comercial; sin archivo/Price TEST no aparece botón de compra; Payment Link legado fuera del recorrido |
| H-08 | YouTube conservado, tres destacados y enlace a catálogo completo; video nuevo de Admin visible públicamente. Reproducción externa pendiente |
| H-09 | Script probado desde servicios aislados detenidos, HTTP verificado; detecta listener, no lo administra |
| H-10 | Referencias 195, 218 y 224 diferenciadas por revisión; inventario nominal no equivale a pruebas eliminadas |
| H-11 | Código consolidado en commits; el pedido sintético, el usuario OTP importado y el `.env.docker` ignorado se identifican por separado del HEAD |

## Guía de aceptación manual del promotor

1. Entrar en [Admin integrado](http://127.0.0.1:8777/backoffice/) con las credenciales y TOTP habituales. Crear un artículo y un video YouTube, publicarlos y revisar [Contenidos](http://127.0.0.1:8777/blog/) y el [catálogo de videos](http://127.0.0.1:8777/blog/videos/).
2. En **Productos digitales**, crear un borrador con nombre, slug, textos, precio de al menos 10.00 MXN, moneda MXN, entorno TEST e identificador lógico privado; cargar un PDF, XLSX o ZIP comercial desde el formulario. Guardar, publicar y ejecutar la acción **Preparar venta y precio Stripe TEST**. Revisar la disponibilidad comercial en el listado y la ficha pública en [Tienda](http://127.0.0.1:8777/tienda/). No hace falta alta manual en Stripe.
3. Comprar con una dirección de prueba mediante la tarjeta oficial `4242 4242 4242 4242`, vencimiento futuro y CVC de prueba. Confirmar que el retorno puede mostrar primero «verificando» y luego «pagado» tras el webhook/conciliador. El listener Stripe CLI debe reenviar a 8777.
4. En [Mailpit](http://127.0.0.1:8778/), abrir el correo de entrega, acceder y descargar. Solicitar recuperación desde la página de acceso, abrir el nuevo correo y comprobar que el enlace anterior se rechaza.
5. Revisar en Admin pedidos, intentos, eventos, verificaciones, derechos, descargas y recuperaciones. Probar también Check PyME, calculadora y recurso gratuito; verificar en móvil real o con un viewport efectivo de 390 px.

La aceptación formal de este recorrido corresponde al promotor. No sustituir el entorno operativo ni fusionar la rama hasta completar la revisión móvil y la decisión sobre datos históricos. Los pendientes jurídicos, Stripe LIVE, correo de producción, GCS productivo, dominio y alojamiento son exclusivos de producción.
