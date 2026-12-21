"""Idempotent role provisioning for the isolated PostgreSQL integration or staging database.

Must run as the database owner (never as mpint02_web), after migrations.
"""

import os

from django.conf import settings
from django.db import connection
from psycopg import sql


if (settings.DJANGO_ENV not in ('local', 'staging')
        or os.getenv('PGDATABASE') != settings.STORE_FINANCE_DATABASE):
    raise SystemExit('This setup is restricted to the isolated integration database.')
if connection.vendor != 'postgresql':
    raise SystemExit('PostgreSQL is required.')
web_user = os.environ['PGWEBUSER']
finance_user = os.environ['PGFINANCEUSER']
if (web_user, finance_user) != ('mpint02_web', 'mpint02_finance'):
    raise SystemExit('Unexpected isolated role names.')
web_password = os.environ['PGWEBPASSWORD']
finance_password = os.environ['PGFINANCEPASSWORD']
if min(len(web_password), len(finance_password)) < 40:
    raise SystemExit('Use independently generated strong passwords.')

with connection.cursor() as cursor:
    for username, password in ((web_user, web_password), (finance_user, finance_password)):
        cursor.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (username,))
        if cursor.fetchone() is None:
            cursor.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {}').format(
                sql.Identifier(username), sql.Literal(password)))
        else:
            cursor.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD {}').format(
                sql.Identifier(username), sql.Literal(password)))
    cursor.execute(sql.SQL('GRANT mp_b03d_executor_test TO {}').format(sql.Identifier(finance_user)))
    cursor.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}, {}').format(
        sql.Identifier(os.environ['PGDATABASE']), sql.Identifier(web_user), sql.Identifier(finance_user)))
    cursor.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}, {}').format(
        sql.Identifier(web_user), sql.Identifier(finance_user)))
    cursor.execute(sql.SQL('GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}').format(sql.Identifier(web_user)))
    cursor.execute(sql.SQL('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}').format(
        sql.Identifier(web_user)))
    cursor.execute("""SELECT tablename FROM pg_tables WHERE schemaname='public'
        AND tablename NOT IN ('store_financialverification', 'store_deliveryentitlement',
            'store_checkoutdeliveryidentity', 'store_checkoutclosureevidence',
            'store_financialinvestigation',
            'store_financialinvestigationobservation',
            'store_orderauditevent', 'store_productfileselectionevent', 'django_migrations')""")
    writable = [row[0] for row in cursor.fetchall()]
    for table in writable:
        cursor.execute(sql.SQL('GRANT INSERT, UPDATE, DELETE ON {} TO {}').format(
            sql.Identifier('public', table), sql.Identifier(web_user)))
    for table in ('store_orderauditevent', 'store_productfileselectionevent'):
        cursor.execute(sql.SQL('GRANT INSERT ON {} TO {}').format(
            sql.Identifier('public', table), sql.Identifier(web_user)))
    cursor.execute(sql.SQL(
        'REVOKE ALL ON store_financialverification, store_deliveryentitlement FROM {}').format(
        sql.Identifier(web_user)))
    cursor.execute("SELECT to_regclass('public.store_checkoutdeliveryidentity') IS NOT NULL")
    if cursor.fetchone()[0]:
        cursor.execute(sql.SQL('REVOKE ALL ON store_checkoutdeliveryidentity FROM {}').format(
            sql.Identifier(web_user)))
    cursor.execute(sql.SQL('GRANT SELECT ON store_financialverification, store_deliveryentitlement TO {}').format(
        sql.Identifier(web_user)))
    cursor.execute(sql.SQL('REVOKE ALL ON store_checkoutclosureevidence FROM {}').format(
        sql.Identifier(web_user)))
    cursor.execute(sql.SQL('GRANT SELECT ON store_checkoutclosureevidence TO {}').format(
        sql.Identifier(web_user)))
    cursor.execute(sql.SQL('REVOKE ALL ON store_financialinvestigation FROM {}').format(sql.Identifier(web_user)))
    cursor.execute(sql.SQL('GRANT SELECT, INSERT ON store_financialinvestigation TO {}').format(sql.Identifier(web_user)))
    cursor.execute(sql.SQL('REVOKE ALL ON store_financialinvestigationobservation FROM {}').format(sql.Identifier(web_user)))
    cursor.execute(sql.SQL('GRANT SELECT ON store_financialinvestigationobservation TO {}').format(sql.Identifier(web_user)))
    cursor.execute(sql.SQL('REVOKE CREATE ON SCHEMA public FROM {}').format(sql.Identifier(web_user)))

print('isolated_postgresql_roles_ready=yes')
