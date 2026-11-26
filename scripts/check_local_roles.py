from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("SELECT current_user, pg_has_role(current_user, 'mp_b03d_executor_test', 'member')")
    role, is_finance = cursor.fetchone()
print('web_role_isolated=' + str(role == 'mpint02_web').lower())
print('web_finance_member=' + str(is_finance).lower())
