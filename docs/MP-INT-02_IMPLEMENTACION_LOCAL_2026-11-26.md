# MP-INT-02 — Versión candidata integrada en entorno aislado

## BL-06C.3 — Reconciliación controlada del candidato (11 de diciembre de 2026)

**Gate:** el respaldo BL06C2_2026-12-11 conserva 1,165/1,165 entradas íntegras y manifiesto SHA-256 `AE6B52EE9EB94D49816A3F9A763680EC63871D4A0135A04197603D4C02F8DAF7`; no se repitió dump ni restauración. `origin/main` (`cbe51c0`) es ancestro del integrado (`7fa1447`). `main` local (`fb64118`) diverge desde `32fd6aa`: seis commits exclusivos frente a 125 del integrado, sin equivalencia de patch ID; tiene además 16 cambios rastreados y 1,125 no rastreados preservados en BL-06C.2. La rama documental del laboratorio `codex/bl01b1-identity-evidence` queda preservada en `6848313`; la candidata dedicada `codex/bl06c3-reconciled-candidate` se creó desde ella en el mismo worktree, sin tocar `main` ni el integrado.

| Fuente | Reconciliación | Tratamiento |
| --- | --- | --- |
| Seis commits exclusivos de `main` (Checkout TEST inicial, Mailpit, recurso privado y actas de aceptación) | La arquitectura y operación posteriores están en el integrado; los commits no son equivalentes por patch ID y contienen migraciones/modelos ya sustituidos. | No hacer cherry-pick ni fusionarlos en bloque; conservar referencias y bundle para revisión final. |
| Diez de 16 archivos rastreados modificados en `main` | Contenido idéntico al integrado al normalizar CRLF/LF: `analytics/tests.py`, `analytics/tracking.py`, `core/views.py`, `templates/base.html`, `contact.html`, `expired.html`, `home.html`, `lead_magnet/resource.html`, `resources.html` y `result.html`. | Ya incorporados semánticamente; no duplicar cambios. |
| `core/tests.py` | La aserción completa de la presentación institucional es compatible con el template integrado; el integrado conserva además la prueba de Copilot ausente en `main`. | Incorporar sólo esa aserción en la candidata; prueba focalizada PostgreSQL 1/1 aprobada. |
| `docs/PLAN_TRABAJO.md`, `static/app.css`, `templates/blog.html`, `break_even.html` y `tools.html` | La copia sucia de `main` contiene historia anterior, cambios visuales o diferencias editoriales; copiarla eliminaría avances integrados (Copilot, catálogo de video y estilos de tienda). | Preservar íntegramente fuera de Git; selección editorial/visual posterior, sin sobrescribir el candidato. |
| 1,125 no rastreados de `main` | 983 archivos son tres copias aisladas del proyecto; 88 son paquete de revisión, 46 artefactos QA; quedan dos documentos, una prueba temporal, un template ya idéntico al integrado y cuatro archivos tar/zip. | Preservados con SHA-256 en BL-06C.2. Excluir copias, archivos generados, respaldos, capturas, prueba temporal y documentos históricos redundantes; revisar por separado cualquier aporte editorial antes de versionarlo. La configuración ignorada y artefactos cifrados permanecen protegidos fuera de Git. |

**Controles y reserva:** sólo cambian una aserción de prueba y este registro documental; `git diff --check` y compilación sintáctica correctos; `core.tests.AboutPageTests` ejecutó 1/1 en PostgreSQL aislado con imagen existente. No cambian modelos, migraciones, finanzas, permisos ni datos. Docker publica 8777/8778, web y Mailpit responden HTTP 200 dentro de su red, pero Windows no tiene conexión TCP a los puertos publicados; el punto de falla está en la publicación hacia el host y su causa exacta queda pendiente sin reinicios ni cambios de red. Finance y Stripe CLI siguen detenidos. **BL-06C.4 requiere resolver esta reserva operativa y obtener autorización de regresión integral final.**

## BL-06C.2 — Preservación y restauración aislada (11 de diciembre de 2026)

**Dictamen: CONFORME CON RESERVAS OPERATIVAS; BL-06C.3 no iniciado.** En `C:\Users\edgat\AppData\Local\MP_INT_02\backups\BL06C2_2026-12-11`, fuera de Git, OneDrive y TEMP, quedó un respaldo con ACL limitadas al usuario, SYSTEM y Administradores. El manifiesto contiene 1,165 archivos (156,443,506 bytes), SHA-256 `AE6B52EE9EB94D49816A3F9A763680EC63871D4A0135A04197603D4C02F8DAF7`, con todas las entradas comprobadas. El resumen protegido `verification_summary.txt` tiene SHA-256 `79F05B2FB7CC6724E49C114B583E56C91DD18CD1B0232C5D0A0E4BFF392EBF68`. Se conservaron bundle Git verificado de todas las referencias, parche binario de los 16 cambios rastreados de `main`, 1,125 archivos no rastreados comprobados contra origen y copia, configuración sensible protegida, dump PostgreSQL, roles, volúmenes privados, media y Mailpit. `main` permaneció sin modificaciones causadas por esta actividad.

`pg_restore --exit-on-error` terminó con salida 0 en la base separada `mp_bl06c2_restore_20261211`. Coincidieron conteos y huellas de las 43 tablas, hoja 0024, ocho derechos y sus consumos, órdenes 5 y 6, eventos 19/30/36/38, 36 funciones, 21 triggers, propietarios/ACL de 82 relaciones y permisos efectivos de web, finance y PUBLIC (240 líneas). Se reprodujeron en la base restaurada los dos permisos `CONNECT` de nivel base que `pg_dump` no incluye. Las 225 restricciones conservan identidad; 18 expresiones CHECK presentan exclusivamente una representación textual distinta de conversiones equivalentes de arreglos al restaurarse. Los cuatro archivos privados mantienen las huellas del manifiesto histórico; las copias aisladas de productos, recursos y Mailpit coinciden con el nuevo respaldo.

Antes de iniciar, C: disponía de 17.08 GB; al terminar, 16.76 GB, por encima del umbral de suspensión de 12 GB. PostgreSQL quedó saludable; web y Mailpit volvieron a estar activos y responden HTTP 200 dentro de Docker. **Reserva operativa:** los puertos publicados 8777/8778 no aceptan conexión desde Windows tras el reinicio de Docker Desktop; investigar antes de BL-06C.3. No apareció un `Errno 5` nuevo: la última línea identificada pertenece al 10/12 a las 23:57 UTC. Un GET interno añadió una fila a cada tabla `analytics_trafficevent`, `analytics_trafficsession` y `django_session` después de fijar el respaldo; no cambió ninguna tabla comercial ni financiera. Finance y Stripe CLI siguen detenidos. El respaldo y su restauración están en la misma unidad física C:, de modo que no cubren una pérdida total de esa unidad.

## BL-06C.1 — Preservación y capacidad de recuperación (10 de diciembre de 2026)

**Respaldo histórico.** El manifiesto inalterado de `MP_INT_02_BL02D3_BACKUP_2026-12-04` conserva su SHA-256 `641160AA0136D26746497A3D212C2BB8C09FC22623AB644BD441F40CAC0C6222`. Hoy sólo 8/13 rutas existen dentro de esa carpeta. Faltan `compose.yaml` (5,317 bytes), dos objetos privados de producto (618 y 22 bytes) y dos recursos privados (31,419 y 1,445 bytes). Son necesarios para restaurar configuración de servicios y los archivos fijados en snapshots históricos; el dump PostgreSQL solo no basta. La verificación del 7/12 documentó 13/13 y restauración aislada satisfactoria; el manifiesto data del 4/12 y la carpeta registra una modificación posterior el 10/12. No hay evidencia suficiente para atribuir la desaparición a una causa concreta. **Copias alternativas:** el `compose.yaml` actual coincide en tamaño y SHA-256 con el manifiesto, y los cuatro archivos privados siguen en los volúmenes integrados con hashes idénticos (4/4). No se reconstruyó el respaldo ni se modificó el manifiesto. La carpeta histórica no es hoy un paquete restaurable autónomo.

**Capacidad medida, sólo lectura.** C: es la única unidad fija preparada, con 15.19 GB libres; G: aparece como unidad fija no preparada y no es destino disponible. PostgreSQL integrado ocupa 80,809,321 bytes en volumen (base lógica 12,352,535); laboratorio, 124,889,472 bytes (base lógica 11,639,831). Volúmenes integrados: productos privados 640 bytes, recursos privados 32,864, media editorial 0 y Mailpit 361,656 bytes. El respaldo histórico de 13 entradas sumaba 439,685 bytes y su dump 258,934; el estado actual añade compras y evidencias posteriores. Como presupuesto inicial, reservar **10 MB** para un nuevo paquete y manifiesto, **250 MB** para base restaurada/WAL/temporales y **500 MB** para base de pruebas, logs y temporales de la regresión; usar **1 GB** como envolvente de planificación, no como garantía de máximo. La medición global `docker system df` falló por el snapshot ausente de la caché ya registrado; antes de ejecutar se requiere gate de escritura/espacio y vigilancia real. No se limpió ni reconstruyó Docker.

**Git y preservación.** `git fetch origin` terminó sin cambios de ramas de trabajo; `origin/main` sigue en `cbe51c0d689e6e22eb77af9a40d6f58c852af174`. `main` permanece en `fb6411805b15774778b5fecbb96617c518af473a`: 6 commits adelante y 24 detrás de `origin/main`, con 16 archivos rastreados modificados, ninguno eliminado y 1,125 archivos no rastreados (~137,401,082 bytes). Los rastreados incluyen lógica/pruebas (`analytics`, `core`), `docs/PLAN_TRABAJO.md` y CSS/plantillas visuales. Los no rastreados se concentran en tres copias aisladas del proyecto (983 archivos), paquete de revisión (88), capturas/artefactos QA (46), archivos tar/zip, documentos y una prueba temporal. Hay configuración `.env.docker` ignorada y dos artefactos cifrados de respaldo (`clave.dpapi`, `operativo.aesgcm`): tratar como sensibles y excluirlos de cualquier incorporación Git. La comparación **de commits** `main..integracion` contiene 82 altas, 8 bajas y 36 modificaciones; no describe por sí sola los cambios sin commit ni autoriza aplicar el diff en bloque. El ancestro común es `32fd6aa38fd643daeaada174025f397007b75f7f`.

**Propuesta, sin ejecutar:** preservar el estado sucio de `main` mediante inventario con hashes y copia protegida fuera del repositorio, separando el diff binario de 16 archivos rastreados, fuentes no rastreadas, artefactos generados y material sensible cifrado/ignorado. Revisión del promotor antes de seleccionar cambios a integrar; no hacer `stash`, `reset`, checkout, cherry-pick ni commit en `main` durante BL-06C.1. Para un respaldo actualizado, usar un directorio protegido fuera de Git y **fuera de `%TEMP%`**, preferentemente bajo `C:\Users\edgat\AppData\Local\MP_INT_02\backups\`, con ACL limitadas y configuración sensible protegida; no usar OneDrive ni G: no preparada. Con finance/Stripe CLI detenidos, pausar controladamente web y Mailpit al fijar la línea base; capturar `pg_dump` consistente, globals/ACL, volúmenes privados y media, Mailpit, configuración, Compose, SHA Git y hoja 0024; generar manifiesto con tamaño/SHA-256. Restaurar en base y directorios separados, verificar conteos y huellas de registros, orden 5, derechos, cuotas, archivos, roles, funciones, restricciones y permisos; comparar con el origen congelado antes de reactivar web/Mailpit. No ejecutar hasta aprobar el gate de espacio/almacenamiento y la intervención sobre servicios.

**Dictamen BL-06C.1:** capacidad aritmética preliminar para un ensayo acotado en C:, **con reservas** por `docker system df` fallido y porque el respaldo histórico está incompleto y desactualizado. No hay segunda unidad preparada. La continuación requiere autorización de respaldo/pausa y una verificación final de espacio y E/S; este dictamen no acredita todavía recuperabilidad actual ni autoriza BL-06C.2.

## BL-06B/06C — Inventario y secuencia propuesta, sin ejecución (10 de diciembre de 2026)

| Control | Estado de solo lectura |
| --- | --- |
| SHA y árboles | Integrado `integracion/cierre-local-2026-11-26` y laboratorio `codex/bl01b1-identity-evidence`: `7fa1447217af822d18bb848e3792b145fc5b6f3c`, sin cambios rastreados; el laboratorio conserva `BL01B_REVISION.diff` fuera de Git. Original `main`: `fb6411805b15774778b5fecbb96617c518af473a`, con cambios rastreados y no rastreados ajenos a este cierre. No se alteró ninguno. |
| Divergencia local y remota | Laboratorio e integrado: 0/0. `main...integracion`: 6/125 commits; ancestro común `32fd6aa38fd643daeaada174025f397007b75f7f`. La referencia **local** `origin/main...integracion` indica 0/101; no se ejecutó `fetch`, por lo que no se afirma que represente el remoto actual. `main` consta 6 adelante y 24 detrás de esa referencia local. Existen 14 worktrees locales, con ramas históricas `feature/*`, integración previa y CI; las referencias remotas locales disponibles son `origin/main`, `origin/chore/ci-node24-actions`, `origin/integracion/conciliacion-2026-11-09` y las `origin/feature/*` de arquitectura, entrega, Stripe e Inflación Copilot. No hay ruta fast-forward directa desde `main` al integrado. |
| Código probado y servido | Última regresión integral PostgreSQL: `2b6e5db6fa420afb1fadda0b2c49a8ccb170f666`, 403/403, salida 0. El integrado actual tiene 33 commits posteriores que afectan 25 archivos y ninguna migración nueva; sus cambios funcionales posteriores cuentan con pruebas focalizadas, pero requieren regresión final. Web monta `/app/store` desde el worktree integrado y los SHA-256 de `admin.py` y `views.py` dentro del contenedor coinciden con los archivos anfitriones. |
| Migraciones y servicios | PostgreSQL integrado y laboratorio saludables, hoja `store.0024_checkout_closure_evidence` registrada en ambos; web integrado y Mailpit activos. Finance integrado detenido, Stripe CLI sin proceso, entorno original detenido. La migración aplicada en la base original no se reconsultó porque ese servicio permanece apagado. Imágenes locales existentes de web, finance y maintenance de ambos proyectos; no se reconstruyeron. |
| Espacio y recuperación | C: **15.23 GB** disponibles. La evidencia integral `MP_INT_02_BL02D2_FULL_V2_2026-12-04.txt` existe: 70,106 bytes y SHA-256 `039CF5C3FF0E841BAE848435B34E215DB1FB18DE0AE927CF42EAB2FC7131FE7E`. El respaldo del 4/12 conserva el manifiesto original (SHA-256 `641160AA0136D26746497A3D212C2BB8C09FC22623AB644BD441F40CAC0C6222`) y la restauración aislada histórica aprobada; al comprobarlo hoy, sólo **8 de las 13 rutas** del manifiesto existen en esa carpeta: faltan `compose.yaml`, dos archivos de producto y dos recursos privados. El dump PostgreSQL histórico permanece. El dump adicional previo a 0022–0024 existe con hash `92B20C7EAD52238FF3BE0ECF0A72152EA98CEC03F7EFD15F7AD337A4EE4AFE25`. Ninguno representa un respaldo íntegro y actual de las compras y cambios posteriores. |

**Ruta propuesta para BL-06C, todavía sin autorización de ejecución:**

1. Preservar los cambios sin commit de `main` y sus artefactos; inventariar propietarios y resolver su destino sin `reset` ni sobrescritura. Actualizar referencias remotas sólo con autorización y revisar diff/ancestro entre `origin/main`, `main` e integrado. La divergencia exige reconciliación revisada; no utilizar fast-forward como supuesto ni merge forzado.
2. Acreditar capacidad de almacenamiento según tamaño real de dump, archivos, base de pruebas y evidencia. Corregir la falta de los cinco componentes del respaldo histórico mediante un **nuevo respaldo actual y restauración aislada verificable**, incluyendo derechos, consumos, archivos, Mailpit, configuración protegida, propietarios y ACL. No utilizar el respaldo incompleto como único punto de recuperación.
3. Construir el candidato Git reconciliado en una rama autorizada y un worktree existente, con revisión de conflictos, diff acumulado, migraciones y permisos. Conservar el integrado operativo y la rama original hasta aprobar el resultado. No incorporar diffs, respaldos, medios de prueba ni credenciales.
4. Sobre el **SHA exacto reconciliado**, ejecutar una sola suite Django completa en PostgreSQL aislado, sin exclusiones, y `node --test store/test_result_polling.cjs`; conservar stdout/stderr, número de pruebas, salida, duración y SHA-256. Ejecutar `manage.py check`, `makemigrations --check --dry-run`, `git diff --check` y pruebas de esquema/roles pertinentes. Los ensayos históricos de migración deben restaurar la hoja física 0024.
5. Someter el candidato y la evidencia a revisión independiente. Completar en staging los casos OBS-04/17 y 22 y el control de navegador OBS-15 antes de habilitar tienda comercial. Obtener decisiones expresas de OBS-03/05/06, orden 5 y las reservas de producción del backlog. Sólo después proponer integración Git, activación y eventual publicación, con respaldo actual restaurable y autorización separada; no se ejecuta push en BL-06A/B.

**Criterio de interrupción:** divergencia no explicada, archivos faltantes en un respaldo presentado como completo, evidencia financiera incompatible, permisos inesperados, errores activos de E/S o espacio insuficiente según estimación, migración/esquema incongruentes, pruebas fallidas o controles de staging no acreditados. Preservar evidencia y entorno, sin reversión destructiva automática.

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
