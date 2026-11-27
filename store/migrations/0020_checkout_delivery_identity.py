"""BL-01B.1: identity evidence and atomic B-03D delivery identity binding.

Reverse is deliberately refused after new orders or evidence. PostgreSQL functions
are restored only while the lab has had no post-migration commercial activity.
"""

from django.db import migrations, models
from django.db.models import Q


IDENTITY_GUARD = """
CREATE FUNCTION public.store_bl01_identity_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public, pg_temp AS $$
BEGIN
  IF TG_OP <> 'INSERT' THEN
    RAISE EXCEPTION 'BL-01B: identity evidence is immutable';
  END IF;
  IF NOT (current_user = 'mp_b03d_owner' AND
          pg_has_role(session_user, 'mp_b03d_executor_test', 'member')) THEN
    RAISE EXCEPTION 'BL-01B: identity evidence requires finance executor';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER store_bl01_identity_guard_trg BEFORE INSERT OR UPDATE OR DELETE
ON public.store_checkoutdeliveryidentity FOR EACH ROW
EXECUTE FUNCTION public.store_bl01_identity_guard();
"""

ACCESS_GUARD = """
CREATE FUNCTION public.store_bl01_access_guard() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_order public.store_order%ROWTYPE;
        v_entitlement public.store_deliveryentitlement%ROWTYPE;
BEGIN
  IF TG_OP='DELETE' THEN
    RAISE EXCEPTION 'BL-01B: delivery access cannot be deleted';
  END IF;
  IF TG_OP='UPDATE' THEN
    IF NEW.entitlement_id IS DISTINCT FROM OLD.entitlement_id
       OR NEW.email IS DISTINCT FROM OLD.email
       OR NEW.public_id IS DISTINCT FROM OLD.public_id
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
      RAISE EXCEPTION 'BL-01B: delivery access identity is immutable';
    END IF;
    RETURN NEW;
  END IF;
  SELECT * INTO v_entitlement FROM public.store_deliveryentitlement
    WHERE id=NEW.entitlement_id;
  SELECT * INTO v_order FROM public.store_order WHERE id=v_entitlement.order_id;
  IF v_entitlement.id IS NULL OR v_order.id IS NULL
     OR v_entitlement.status<>'active' OR v_order.state<>'paid'
     OR v_entitlement.environment<>v_order.environment
     OR v_order.buyer_email='' OR NEW.email<>lower(btrim(v_order.buyer_email)) THEN
    RAISE EXCEPTION 'BL-01B: delivery access requires authorized identity';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER store_bl01_access_guard_trg BEFORE INSERT OR UPDATE OR DELETE
ON public.store_deliveryaccess FOR EACH ROW
EXECUTE FUNCTION public.store_bl01_access_guard();
"""

IDENTITY_RECORD = """
CREATE FUNCTION public.store_bl01_record_identity(
  p_verification bigint, p_key uuid, p_result text, p_email text
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_order_id bigint;
        v_attempt_id bigint;
        v_order public.store_order%ROWTYPE;
        v_verification public.store_financialverification%ROWTYPE;
        v_existing public.store_checkoutdeliveryidentity%ROWTYPE;
        v_email text;
        v_result text;
        v_id bigint;
BEGIN
  IF NOT pg_has_role(session_user, 'mp_b03d_executor_test', 'member')
     OR p_key IS NULL OR p_result NOT IN ('valid','absent','invalid','conflict') THEN
    RAISE EXCEPTION 'BL-01B: unauthorized identity observation';
  END IF;
  SELECT order_id, attempt_id INTO v_order_id, v_attempt_id
    FROM public.store_financialverification WHERE id=p_verification;
  IF v_order_id IS NULL THEN RAISE EXCEPTION 'BL-01B: unknown verification'; END IF;
  -- Same acquisition order as B-03D confirmation; no provider call under locks.
  SELECT * INTO v_order FROM public.store_order WHERE id=v_order_id FOR UPDATE;
  PERFORM 1 FROM public.store_paymentattempt WHERE id=v_attempt_id FOR UPDATE;
  PERFORM 1 FROM public.store_checkoutrequest WHERE attempt_id=v_attempt_id FOR UPDATE;
  SELECT * INTO v_verification FROM public.store_financialverification
    WHERE id=p_verification FOR UPDATE;
  IF v_verification.id IS NULL OR v_verification.order_id<>v_order_id
     OR v_verification.attempt_id<>v_attempt_id
     OR v_verification.state NOT IN ('ready','pending_delivery','review','applied') THEN
    RAISE EXCEPTION 'BL-01B: identity correlation changed';
  END IF;
  v_email := lower(btrim(coalesce(p_email,'')));
  IF p_result IN ('absent','invalid') THEN
    IF v_email<>'' THEN RAISE EXCEPTION 'BL-01B: invalid values cannot be stored'; END IF;
  ELSIF length(v_email)>254
     OR v_email !~ '^[a-z0-9.!#$%&''*+/=?^_`{|}~-]+@[a-z0-9.-]+[.][a-z0-9-]{2,63}$'
     OR position('..' in v_email)>0
     OR split_part(v_email,'@',1) ~ '(^[.]|[.]$)'
     OR split_part(v_email,'@',2) ~ '(^-|-$|[.]-|-[.])' THEN
    RAISE EXCEPTION 'BL-01B: invalid normalized email';
  END IF;
  SELECT * INTO v_existing FROM public.store_checkoutdeliveryidentity
    WHERE observation_key=p_key FOR UPDATE;
  IF v_existing.id IS NOT NULL THEN
    IF v_existing.verification_id<>p_verification
       OR v_existing.email<>v_email
       OR (v_existing.result<>p_result AND
           NOT (p_result='valid' AND v_existing.result='conflict')) THEN
      RAISE EXCEPTION 'BL-01B: conflicting observation key';
    END IF;
    RETURN v_existing.id;
  END IF;
  v_result := p_result;
  IF p_result='valid' AND (
    (v_order.state='paid' AND
      (v_order.buyer_email='' OR lower(btrim(v_order.buyer_email))<>v_email))
    OR EXISTS (
    SELECT 1 FROM public.store_checkoutdeliveryidentity i
    JOIN public.store_financialverification related ON related.id=i.verification_id
    WHERE related.order_id=v_verification.order_id
      AND related.attempt_id=v_verification.attempt_id
      AND related.provider_account_id=v_verification.provider_account_id
      AND related.environment=v_verification.environment
      AND related.session_id=v_verification.session_id
      AND related.payment_intent_id=v_verification.payment_intent_id
      AND (i.result<>'valid' OR i.email<>v_email)
    )
  ) THEN
    v_result := 'conflict';
  END IF;
  INSERT INTO public.store_checkoutdeliveryidentity
    (verification_id, observation_key, email, source, result, observed_at)
  VALUES (p_verification, p_key, v_email,
    'stripe_session_customer_details', v_result, now()) RETURNING id INTO v_id;
  INSERT INTO public.store_orderauditevent
    (order_id, attempt_id, operation_id, subject, actor, actor_ref,
     action, from_state, to_state, reason, correlation_id, occurred_at)
  VALUES (v_order_id, v_attempt_id, gen_random_uuid(), 'attempt', 'system',
    'finance_test', 'delivery_identity_observed', '', '', v_result, p_key, now());
  RETURN v_id;
END $$;
"""

IDENTITY_RESULT = """
CREATE FUNCTION public.store_bl01_identity_result(p_key uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_result text;
        v_email text;
        v_verification_id bigint;
        v_verification public.store_financialverification%ROWTYPE;
BEGIN
  IF NOT pg_has_role(session_user, 'mp_b03d_executor_test', 'member') THEN
    RAISE EXCEPTION 'BL-01B: unauthorized identity result';
  END IF;
  SELECT i.result, i.email, i.verification_id
    INTO v_result, v_email, v_verification_id
    FROM public.store_checkoutdeliveryidentity i
    WHERE i.observation_key=p_key;
  SELECT * INTO v_verification FROM public.store_financialverification
    WHERE id=v_verification_id;
  IF v_verification.id IS NOT NULL AND EXISTS (
    SELECT 1 FROM public.store_checkoutdeliveryidentity other
    JOIN public.store_financialverification related
      ON related.id=other.verification_id
    WHERE related.order_id=v_verification.order_id
      AND related.attempt_id=v_verification.attempt_id
      AND related.provider_account_id=v_verification.provider_account_id
      AND related.environment=v_verification.environment
      AND related.session_id=v_verification.session_id
      AND related.payment_intent_id=v_verification.payment_intent_id
      AND other.observation_key<>p_key
      AND (other.result<>'valid' OR other.email<>v_email)
  ) THEN
    RETURN 'conflict';
  END IF;
  RETURN v_result;
END $$;
"""

ORDER_IDENTITY_GUARD = """    IF NEW.buyer_email IS DISTINCT FROM OLD.buyer_email AND NOT (
      current_user = 'mp_b03d_owner'
      AND pg_has_role(session_user, 'mp_b03d_executor_test', 'member')
      AND OLD.state='awaiting_payment' AND NEW.state='paid'
      AND OLD.buyer_email='' AND NEW.buyer_email<>''
      AND EXISTS (
        SELECT 1 FROM public.store_financialverification f
        JOIN public.store_checkoutdeliveryidentity i ON i.verification_id=f.id
        WHERE f.order_id=OLD.id AND f.state='ready'
          AND i.result='valid' AND i.email=NEW.buyer_email
          AND NOT EXISTS (
            SELECT 1 FROM public.store_checkoutdeliveryidentity other
            JOIN public.store_financialverification related
              ON related.id=other.verification_id
            WHERE related.order_id=f.order_id
              AND related.attempt_id=f.attempt_id
              AND related.provider_account_id=f.provider_account_id
              AND related.environment=f.environment
              AND related.session_id=f.session_id
              AND related.payment_intent_id=f.payment_intent_id
              AND (other.result<>'valid' OR other.email<>i.email))
      )
    ) THEN
      RAISE EXCEPTION 'BL-01B: delivery identity is protected';
    END IF;
"""

CONFIRM_IDENTITY_GUARD = """     OR NOT EXISTS (
       SELECT 1 FROM public.store_checkoutdeliveryidentity i
       WHERE i.verification_id=v_check.id AND i.result='valid'
         AND i.email<>''
         AND (v_order.buyer_email='' OR lower(btrim(v_order.buyer_email))=i.email)
         AND NOT EXISTS (
           SELECT 1 FROM public.store_checkoutdeliveryidentity other
           JOIN public.store_financialverification related
             ON related.id=other.verification_id
           WHERE related.order_id=v_check.order_id
             AND related.attempt_id=v_check.attempt_id
             AND related.provider_account_id=v_check.provider_account_id
             AND related.environment=v_check.environment
             AND related.session_id=v_check.session_id
             AND related.payment_intent_id=v_check.payment_intent_id
             AND (other.result<>'valid' OR other.email<>i.email))
     )
     OR EXISTS (
       SELECT 1 FROM public.store_financialverification issue
       WHERE issue.order_id=v_order.id AND issue.state='review'
         AND issue.reason_code IN ('identity_absent','identity_invalid',
                                   'identity_conflict','identity_mismatch')
     )
"""


def _replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('BL-01B: prior financial function differs from the reviewed version')
    return source.replace(old, new, 1)


def _remove_between_once(source, start, end):
    if source.count(start) != 1 or source.count(end) != 1:
        raise RuntimeError('BL-01B: financial function does not match the reviewed boundary')
    left = source.index(start)
    right = source.index(end, left + len(start))
    return source[:left] + source[right:]


def _function(cursor, name):
    cursor.execute('SELECT pg_get_functiondef(%s::regprocedure)', (name,))
    return cursor.fetchone()[0]


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('REVOKE ALL ON public.store_checkoutdeliveryidentity FROM PUBLIC')
        cursor.execute('REVOKE ALL ON SEQUENCE public.store_checkoutdeliveryidentity_id_seq FROM PUBLIC')
        cursor.execute('GRANT SELECT, INSERT, UPDATE ON public.store_checkoutdeliveryidentity TO mp_b03d_owner')
        cursor.execute('GRANT USAGE, SELECT ON SEQUENCE public.store_checkoutdeliveryidentity_id_seq TO mp_b03d_owner')
        cursor.execute(IDENTITY_GUARD)
        cursor.execute(ACCESS_GUARD)
        cursor.execute('REVOKE ALL ON FUNCTION public.store_bl01_identity_guard() FROM PUBLIC')
        cursor.execute('REVOKE ALL ON FUNCTION public.store_bl01_access_guard() FROM PUBLIC')
        cursor.execute(IDENTITY_RECORD)
        cursor.execute('ALTER FUNCTION public.store_bl01_record_identity(bigint,uuid,text,text) OWNER TO mp_b03d_owner')
        cursor.execute('REVOKE ALL ON FUNCTION public.store_bl01_record_identity(bigint,uuid,text,text) FROM PUBLIC')
        cursor.execute('GRANT EXECUTE ON FUNCTION public.store_bl01_record_identity(bigint,uuid,text,text) TO mp_b03d_executor_test')
        cursor.execute(IDENTITY_RESULT)
        cursor.execute('ALTER FUNCTION public.store_bl01_identity_result(uuid) OWNER TO mp_b03d_owner')
        cursor.execute('REVOKE ALL ON FUNCTION public.store_bl01_identity_result(uuid) FROM PUBLIC')
        cursor.execute('GRANT EXECUTE ON FUNCTION public.store_bl01_identity_result(uuid) TO mp_b03d_executor_test')
        order = _function(cursor, 'public.store_r01_order_guard()')
        order = _replace_once(order,
            "IF NEW.state <> 'created' OR NEW.paid_at IS NOT NULL",
            "IF NEW.state <> 'created' OR NEW.buyer_email <> '' OR NEW.paid_at IS NOT NULL")
        order = _replace_once(order,
            '    IF NEW.paid_at IS DISTINCT FROM OLD.paid_at AND NOT (',
            ORDER_IDENTITY_GUARD + '    IF NEW.paid_at IS DISTINCT FROM OLD.paid_at AND NOT (')
        cursor.execute(order)
        confirm = _function(cursor, 'public.store_b03d_confirm(bigint)')
        confirm = _replace_once(confirm,
            "     OR v_order.file_key_snapshot='' OR v_order.file_revision_snapshot=''",
            CONFIRM_IDENTITY_GUARD + "     OR v_order.file_key_snapshot='' OR v_order.file_revision_snapshot=''")
        confirm = _replace_once(confirm,
            "  UPDATE public.store_order SET state='paid', paid_at=v_check.paid_at,",
            "  UPDATE public.store_order SET buyer_email=CASE WHEN v_order.buyer_email='' THEN\n"
            "    (SELECT i.email FROM public.store_checkoutdeliveryidentity i\n"
            "     WHERE i.verification_id=v_check.id AND i.result='valid'\n"
            "     ORDER BY i.id LIMIT 1) ELSE v_order.buyer_email END,\n"
            "     state='paid', paid_at=v_check.paid_at,")
        cursor.execute(confirm)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('SELECT EXISTS(SELECT 1 FROM public.store_checkoutdeliveryidentity)')
        if cursor.fetchone()[0]:
            raise RuntimeError('BL-01B: identity evidence exists; preserve it and suspend new grants')
        cursor.execute("""SELECT EXISTS(
          SELECT 1 FROM public.store_order o
          WHERE o.created_at > (SELECT applied FROM django_migrations
            WHERE app='store' AND name='0020_checkout_delivery_identity')
        )""")
        if cursor.fetchone()[0]:
            raise RuntimeError('BL-01B: new orders exist; rollback requires a reviewed transition')
        order = _function(cursor, 'public.store_r01_order_guard()')
        order = _remove_between_once(order,
            '    IF NEW.buyer_email IS DISTINCT FROM OLD.buyer_email AND NOT (',
            '    IF NEW.paid_at IS DISTINCT FROM OLD.paid_at AND NOT (')
        new_insert = "IF NEW.state <> 'created' OR NEW.buyer_email <> '' OR NEW.paid_at IS NOT NULL"
        old_insert = "IF NEW.state <> 'created' OR NEW.paid_at IS NOT NULL"
        if new_insert in order:
            order = _replace_once(order, new_insert, old_insert)
        elif order.count(old_insert) != 1:
            raise RuntimeError('BL-01B: order insert guard differs from the reviewed version')
        cursor.execute(order)
        confirm = _function(cursor, 'public.store_b03d_confirm(bigint)')
        confirm = _remove_between_once(confirm,
            '     OR NOT EXISTS (\n       SELECT 1 FROM public.store_checkoutdeliveryidentity i',
            "     OR v_order.file_key_snapshot='' OR v_order.file_revision_snapshot=''")
        confirm = _replace_once(confirm,
            "  UPDATE public.store_order SET buyer_email=CASE WHEN v_order.buyer_email='' THEN\n"
            "    (SELECT i.email FROM public.store_checkoutdeliveryidentity i\n"
            "     WHERE i.verification_id=v_check.id AND i.result='valid'\n"
            "     ORDER BY i.id LIMIT 1) ELSE v_order.buyer_email END,\n"
            "     state='paid', paid_at=v_check.paid_at,",
            "  UPDATE public.store_order SET state='paid', paid_at=v_check.paid_at,")
        cursor.execute(confirm)
        cursor.execute('DROP FUNCTION public.store_bl01_record_identity(bigint,uuid,text,text)')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl01_identity_result(uuid)')
        cursor.execute('DROP TRIGGER IF EXISTS store_bl01_access_guard_trg ON public.store_deliveryaccess')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl01_access_guard()')
        cursor.execute('DROP TRIGGER store_bl01_identity_guard_trg ON public.store_checkoutdeliveryidentity')
        cursor.execute('DROP FUNCTION public.store_bl01_identity_guard()')


class Migration(migrations.Migration):
    dependencies = [('store', '0019_product_version_download_name')]

    operations = [
        migrations.CreateModel(
            name='CheckoutDeliveryIdentity',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('observation_key', models.UUIDField(unique=True, editable=False)),
                ('email', models.EmailField(blank=True, max_length=254)),
                ('source', models.CharField(default='stripe_session_customer_details', max_length=48)),
                ('result', models.CharField(choices=[('valid', 'Válida'), ('absent', 'Ausente'),
                    ('invalid', 'Inválida'), ('conflict', 'Contradictoria')], max_length=8)),
                ('observed_at', models.DateTimeField()),
                ('verification', models.ForeignKey(on_delete=models.PROTECT,
                    related_name='delivery_identities', to='store.financialverification')),
            ],
        ),
        migrations.AddIndex(model_name='checkoutdeliveryidentity',
            index=models.Index(fields=['verification', 'observed_at'], name='store_id_verif_seen_idx')),
        migrations.AddConstraint(model_name='checkoutdeliveryidentity',
            constraint=models.CheckConstraint(condition=Q(result__in=['valid','absent','invalid','conflict']),
                name='store_identity_result')),
        migrations.AddConstraint(model_name='checkoutdeliveryidentity',
            constraint=models.CheckConstraint(condition=Q(source='stripe_session_customer_details'),
                name='store_identity_source')),
        migrations.AddConstraint(model_name='checkoutdeliveryidentity',
            constraint=models.CheckConstraint(condition=(Q(result__in=['valid','conflict']) & ~Q(email='')) |
                (Q(result__in=['absent','invalid']) & Q(email='')),
                name='store_identity_email_shape')),
        migrations.RunPython(install, uninstall),
    ]
