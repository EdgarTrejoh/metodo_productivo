# Staging en Render — guía de montaje

**Estado:** propuesta del 21-dic-2026, pendiente de aprobación del promotor. Sustituye a Google Cloud como destino de staging solo si se aprueba; hasta entonces [O-02](O-02_PREPARACION_STAGING.md) sigue vigente. Alcance: staging con Stripe **TEST**, sin cobros LIVE ni datos personales reales.

## Qué cambia en el código

| Cambio | Archivo | Motivo |
| --- | --- | --- |
| `MEDIA_ROOT` configurable | `config/settings.py` | Render monta un disco por servicio; imágenes, Excel y productos viven en `/var/data`. |
| SMTP con usuario, contraseña y TLS/SSL; remitente `DJANGO_DEFAULT_FROM_EMAIL` | `config/settings.py` | Resend exige autenticación; staging con SMTP rechaza el remitente `localhost.invalid`. |
| Stripe TEST permitido en staging | `store/views.py` | Antes solo en local. Staging vende únicamente productos con `stripe_environment='test'`; no existe adaptador LIVE. |
| Base del trabajador financiero declarada (`STORE_FINANCE_DATABASE`) | `config/settings.py`, `process_test_payments.py`, `provision_local_roles.py` | Antes fija a `mp_int_02_integration`. Los nombres de rol `mpint02_web` y `mpint02_finance` no cambian porque las migraciones los usan. |
| Paso previo al despliegue | `scripts/render_predeploy.py` | Como propietario: crea los logins, migra una vez por versión y reaplica permisos mínimos. Idempotente. |
| Blueprint | `render.yaml` | Servicio web Docker con disco de 1 GB, trabajo programado cada 5 min y PostgreSQL 16 privado. |

## Verificar antes de crear recursos

1. **Región:** `render.yaml` usa `ohio`. No se puede cambiar después; elegir entre `ohio` y `virginia`.
2. **CREATEROLE:** la migración 0016 crea roles NOLOGIN. El paso previo se detiene si el usuario propietario de Render no tiene `CREATEROLE`. Comprobar el primer día con `SELECT rolcreaterole FROM pg_roles WHERE rolname = current_user;`.
3. **Nombres de plan:** el Blueprint usa `0.5c-512mb` (web) y `0.1c-256mb` (base), según la especificación vigente. Confirmar precio en el panel antes de aplicar.

## Montaje

1. Crear el Blueprint desde el repositorio y capturar las variables `sync: false` (secretos de 40 o más caracteres generados aparte; `DJANGO_SECRET_KEY` de 50 o más).
2. Poner en `PGHOST` el host interno de la base (página de la base en Render). El servicio web y el trabajo programado usan el rol `mpint02_web`; el paso previo usa el propietario.
3. Subir `config.yaml` como *Secret File* del servicio web (queda en `/etc/secrets/config.yaml`). No va en Git ni en la imagen.
4. Desplegar. El paso previo debe terminar con `render_predeploy_ready=yes`.
5. Desde el shell del servicio web: crear el usuario del panel con OTP y copiar el Excel del recurso a `/var/data/private_resources/`. Los archivos de producto se cargan desde el panel.
6. Resend: verificar el dominio (SPF y DKIM) y usar un remitente de ese dominio en `DJANGO_DEFAULT_FROM_EMAIL`.
7. Stripe TEST: crear el endpoint `https://<host de staging>/tienda/stripe/webhook/` y guardar su `whsec_` en `STRIPE_TEST_WEBHOOK_SECRET`.
8. Pruebas: rutas principales, compra TEST completa, aviso de pago repetido, celular real, permisos del panel y restauración de un respaldo.

## Límites conocidos

- Con disco, el servicio queda en **una sola instancia** y se interrumpe unos segundos en cada despliegue.
- El paso previo y los trabajos programados **no ven el disco**. El trabajador financiero solo usa base, Stripe TEST y correo.
- Render guarda una instantánea diaria del disco por 7 días; la restauración es total.
- No se configuró `healthCheckPath`: con `SECURE_SSL_REDIRECT` y `ALLOWED_HOSTS` estrictos, la sonda interna podría recibir 301 o 400. Evaluarlo en el primer despliegue.
- La dirección `onrender.com` es pública. Usar solo datos sintéticos y evitar indexación hasta decidir el control de acceso.
- El trabajador corre cada 5 minutos; el aviso de pago de Stripe sigue siendo la vía principal de confirmación.
