"""Paso previo al despliegue en Render (staging): roles, migraciones y permisos.

Render ejecuta este archivo una vez por versión, antes de arrancar Gunicorn, con
`python scripts/render_predeploy.py`. Se conecta como propietario de la base
(PGOWNERUSER/PGOWNERPASSWORD), nunca como el rol web limitado:

1. Crea o actualiza los logins mpint02_web y mpint02_finance. Las migraciones
   conceden permisos a mpint02_web, así que el rol debe existir antes.
2. Ejecuta `migrate --noinput` una sola vez por versión.
3. Reaplica los permisos mínimos con scripts/provision_local_roles.py.

No crea bases, no borra datos y es idempotente.
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

if os.getenv('DJANGO_ENV') != 'staging':
    raise SystemExit('render_predeploy.py solo se ejecuta con DJANGO_ENV=staging.')
# El servicio web ya se conecta como el rol limitado: reutiliza esas credenciales.
os.environ.setdefault('PGWEBUSER', os.getenv('PGUSER', ''))
os.environ.setdefault('PGWEBPASSWORD', os.getenv('PGPASSWORD', ''))
for name in ('PGOWNERUSER', 'PGOWNERPASSWORD', 'PGWEBUSER', 'PGWEBPASSWORD',
             'PGFINANCEUSER', 'PGFINANCEPASSWORD'):
    if not os.getenv(name, '').strip():
        raise SystemExit(f'Falta {name}.')
if os.environ['PGOWNERUSER'] in (os.environ['PGWEBUSER'], os.environ['PGFINANCEUSER']):
    raise SystemExit('El propietario debe ser distinto de los roles web y financiero.')

# La conexión de Django usa el propietario solo dentro de este proceso.
os.environ['PGUSER'] = os.environ['PGOWNERUSER']
os.environ['PGPASSWORD'] = os.environ['PGOWNERPASSWORD']
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402
from psycopg import sql  # noqa: E402

web_user = os.environ['PGWEBUSER']
finance_user = os.environ['PGFINANCEUSER']
if (web_user, finance_user) != ('mpint02_web', 'mpint02_finance'):
    raise SystemExit('Las migraciones exigen los roles mpint02_web y mpint02_finance.')

with connection.cursor() as cursor:
    # PostgreSQL 16: un propietario con CREATEROLE (sin superusuario, como en Render)
    # necesita SET/INHERIT sobre los roles que crea la migración 0016 para poder
    # transferirles la propiedad de las funciones financieras.
    cursor.execute("SELECT rolcreaterole OR rolsuper FROM pg_roles WHERE rolname = current_user")
    if not cursor.fetchone()[0]:
        raise SystemExit('El propietario de la base necesita CREATEROLE para las migraciones.')
    cursor.execute("SET createrole_self_grant = 'set, inherit'")
    for username, password in ((web_user, os.environ['PGWEBPASSWORD']),
                               (finance_user, os.environ['PGFINANCEPASSWORD'])):
        if len(password) < 40:
            raise SystemExit('Usa contraseñas generadas de 40 caracteres o más.')
        cursor.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (username,))
        verb = 'ALTER' if cursor.fetchone() else 'CREATE'
        cursor.execute(sql.SQL(verb + ' ROLE {} LOGIN PASSWORD {}').format(
            sql.Identifier(username), sql.Literal(password)))
print('render_roles_ready=yes')

call_command('migrate', interactive=False, verbosity=1)

exec(compile((BASE_DIR / 'scripts' / 'provision_local_roles.py').read_text(),
             'provision_local_roles.py', 'exec'))
print('render_predeploy_ready=yes')
