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

El usuario administrador activo y su dispositivo TOTP confirmado se trasladaron desde el entorno operativo mediante una transferencia en memoria y una lectura de origen sin modificaciones. Se verificó 1 administrador activo y 1 dispositivo confirmado en la base aislada. Se usan las credenciales y el autenticador habituales; no se incluyen en este documento. No se ha verificado aún el inicio de sesión humano ni las altas editoriales y comerciales en el Admin integrado.

## Identificación y límites de la versión

- Rama: `integracion/cierre-local-2026-11-26`, basada en `origin/main` `cbe51c0`.
- Commits de integración: `6e026fd`, `bc0a219`, `1aa1376`, `eb1b2ba`, `5507059`. La versión efectivamente probada es `5507059` más la importación aislada de administrador/OTP y datos sintéticos, sin cambios pendientes de código en ese punto.
- Proyecto Docker: `mpint02integration`; PostgreSQL, Mailpit, medios y archivos privados en volúmenes exclusivos. La configuración sensible reside únicamente en `.env.docker` ignorado por Git.
- Dependencias: Python 3.12, Django 5.2.18, PostgreSQL 16, Mailpit 1.27 y Stripe SDK definido en `requirements.txt`.
- Migraciones aplicadas **solo** a la base aislada: cadena remota `store` 0001–0016 y nuevas 0017–0019. `makemigrations --check --dry-run`: sin cambios detectados. No se ejecutó ninguna migración integrada sobre la base operativa.
- Datos sintéticos: un producto digital de 20.00 MXN publicado, con archivo privado y Price TEST; órdenes de exploración y un pedido TEST confirmado. Los pedidos previos con resultado incierto o en revisión se conservaron por trazabilidad. Un pago TEST previo quedó en revisión porque Stripe había usado `automatic_async`, incompatible con la regla B-03D `capture_method=automatic`. El nuevo Checkout solicita `automatic` explícitamente. No se infirió ni concedió un derecho sobre el pedido en revisión.

## Reutilización y conciliación por componente

| Componente | Reutilizado / adaptado / nuevo | Evidencia |
| --- | --- | --- |
| Portal, Home, Check, calculadora, recurso, Inflación Copilot | Se conservó la base remota y se adaptaron plantillas locales; Inflación Copilot sigue siendo enlace externo | Navegación, cálculo 20 unidades para 1,000/100/50 MXN, Check completo con PDF y plantilla Excel desde navegador |
| Artículos y videos | Se conservó el modelo y Admin; se adaptó la experiencia local y se añadió catálogo completo de videos publicados | Suite PostgreSQL; listado público accesible, vacío en la base aislada. Altas desde Admin aún no ejecutadas aquí |
| Productos | Se conservó `DigitalProduct`; se adaptó el formulario Admin para cargar un archivo privado y seleccionar versión; se añadió sincronización TEST idempotente de Product y Price | API TEST creó/reutilizó Product/Price; producto sintético visible y comprable. Falta alta de uno nuevo exclusivamente desde Admin en navegador |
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

## Matriz E2E técnica

`VT` = verificado técnicamente; `PV` = parcialmente verificado; `NE` = no ejecutado. Ningún estado implica aceptación del promotor.

| ID | Estado | Método y evidencia; límite o validación manual pendiente |
| --- | --- | --- |
| 01 | PV | Home, menú, secciones principales, pie y breadcrumbs en navegador; falta barrido de todos los enlaces |
| 02 | NE | Alta de artículo desde Admin integrado pendiente del inicio de sesión OTP del promotor |
| 03 | PV | Vista pública y pruebas automáticas; catálogo aislado vacío, falta artículo nuevo de Admin |
| 04 | NE | Alta de video desde Admin integrado pendiente |
| 05 | PV | Catálogo público accesible y pruebas automáticas; sin video publicado para reproducir aquí |
| 06 | PV | Formulario y acción Admin implementados; producto sintético creado por herramienta de desarrollo, no desde Admin en navegador |
| 07 | VT | Producto sintético publicado visible en tienda y ficha; falta repetir con producto nuevo de Admin |
| 08 | VT | Formulario de compra y creación de sesión Stripe TEST desde navegador |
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
| 21 | NE | Listados Admin configurados como solo lectura; consulta humana desde navegador pendiente de sesión OTP |
| 22 | NE | Se intentó vista 390 px; la herramienta mantuvo ancho efectivo de 1280 px. Repetir en navegador móvil real |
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
| H-08 | YouTube conservado, tres destacados y enlace a catálogo completo; base aislada sin videos publicados |
| H-09 | Script probado desde servicios aislados detenidos, HTTP verificado; detecta listener, no lo administra |
| H-10 | Referencias 195, 218 y 224 diferenciadas por revisión; inventario nominal no equivale a pruebas eliminadas |
| H-11 | Código consolidado en commits; el pedido sintético, el usuario OTP importado y el `.env.docker` ignorado se identifican por separado del HEAD |

## Guía de aceptación manual del promotor

1. Entrar en [Admin integrado](http://127.0.0.1:8777/backoffice/) con las credenciales y TOTP habituales. Crear un artículo y un video YouTube, publicarlos y revisar [Contenidos](http://127.0.0.1:8777/blog/) y el [catálogo de videos](http://127.0.0.1:8777/blog/videos/).
2. En **Productos digitales**, crear un borrador con nombre, slug, textos, precio de al menos 10.00 MXN, moneda MXN, entorno TEST e identificador lógico privado; cargar un PDF, XLSX o ZIP comercial desde el formulario. Guardar, publicar y ejecutar la acción **Preparar venta y precio Stripe TEST**. Revisar la disponibilidad comercial en el listado y la ficha pública en [Tienda](http://127.0.0.1:8777/tienda/). No hace falta alta manual en Stripe.
3. Comprar con una dirección de prueba mediante la tarjeta oficial `4242 4242 4242 4242`, vencimiento futuro y CVC de prueba. Confirmar que el retorno puede mostrar primero «verificando» y luego «pagado» tras el webhook/conciliador. El listener Stripe CLI debe reenviar a 8777.
4. En [Mailpit](http://127.0.0.1:8778/), abrir el correo de entrega, acceder y descargar. Solicitar recuperación desde la página de acceso, abrir el nuevo correo y comprobar que el enlace anterior se rechaza.
5. Revisar en Admin pedidos, intentos, eventos, verificaciones, derechos, descargas y recuperaciones. Probar también Check PyME, calculadora y recurso gratuito; verificar en móvil real o con un viewport efectivo de 390 px.

La aceptación formal de este recorrido corresponde al promotor. No sustituir el entorno operativo ni fusionar la rama hasta completar las pruebas Admin, móvil y la decisión sobre datos históricos. Los pendientes jurídicos, Stripe LIVE, correo de producción, GCS productivo, dominio y alojamiento son exclusivos de producción.
