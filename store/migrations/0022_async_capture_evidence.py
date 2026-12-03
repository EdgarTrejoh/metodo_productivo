"""Durable Charge facts for TEST automatic_async; no historical backfill."""

from django.db import migrations, models
from django.db.models import Q


ASYNC_SIGNATURE = ('public.store_b03d_record_async(uuid,bigint,bigint,bigint,text,text,'
                   'text,text,text,timestamptz,bigint,text,text,text,integer,text,text,'
                   'text,text,text,bigint,bigint,text,text,text,text,boolean,bigint,bigint,text,bigint,boolean)')

ASYNC_RECORD = """
CREATE FUNCTION public.store_b03d_record_async(
  p_key uuid, p_order bigint, p_attempt bigint, p_event bigint,
  p_account text, p_environment text, p_session text, p_intent text,
  p_success_event text, p_paid_at timestamptz, p_amount bigint,
  p_currency text, p_price text, p_product text, p_quantity integer,
  p_state text, p_reason text, p_session_status text, p_session_payment text,
  p_intent_status text, p_received bigint, p_capturable bigint, p_charge text,
  p_charge_intent text, p_charge_account text, p_charge_environment text,
  p_captured boolean,
  p_charge_amount bigint, p_captured_amount bigint, p_charge_currency text,
  p_refunded bigint, p_disputed boolean
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_order public.store_order%ROWTYPE;
        v_attempt public.store_paymentattempt%ROWTYPE;
        v_request public.store_checkoutrequest%ROWTYPE;
        v_existing public.store_financialverification%ROWTYPE;
        v_id bigint;
BEGIN
  IF NOT pg_has_role(session_user, 'mp_b03d_executor_test', 'member')
     OR p_environment <> 'test' OR p_state NOT IN ('review','pending_delivery','ready')
     OR p_reason !~ '^[a-z0-9_]{0,80}$' THEN
    RAISE EXCEPTION 'B-03D: unauthorized async verification';
  END IF;
  -- Same acquisition order as the existing B-03D record and confirm functions.
  SELECT * INTO v_order FROM public.store_order WHERE id=p_order FOR UPDATE;
  SELECT * INTO v_attempt FROM public.store_paymentattempt WHERE id=p_attempt FOR UPDATE;
  SELECT * INTO v_request FROM public.store_checkoutrequest WHERE attempt_id=p_attempt FOR UPDATE;
  IF v_order.id IS NULL OR v_attempt.id IS NULL OR v_request.id IS NULL
     OR v_attempt.order_id <> v_order.id OR v_request.state <> 'bound'
     OR NOT (
       (v_order.state='awaiting_payment' AND v_attempt.state='session_open')
       OR (p_state='review' AND v_order.state='paid'
           AND v_attempt.state='succeeded' AND v_attempt.payment_intent_id=p_intent
           AND v_order.paid_at IS NOT DISTINCT FROM p_paid_at
           AND EXISTS (SELECT 1 FROM public.store_financialverification applied
             JOIN public.store_deliveryentitlement entitlement
               ON entitlement.order_id=applied.order_id
             WHERE applied.order_id=p_order AND applied.attempt_id=p_attempt
               AND applied.state='applied' AND applied.session_id=p_session
               AND applied.payment_intent_id=p_intent
               AND applied.success_event_id=p_success_event
               AND entitlement.source_attempt_id=p_attempt)))
     OR v_request.session_id <> p_session OR v_attempt.checkout_session_id <> p_session
     OR v_attempt.provider_account_id <> p_account
     OR v_attempt.environment <> p_environment OR v_order.environment <> p_environment
     OR v_attempt.amount_minor <> p_amount OR v_order.amount_minor <> p_amount
     OR v_attempt.currency <> p_currency OR v_order.currency <> p_currency
     OR v_order.stripe_price_id_snapshot <> p_price
     OR v_order.stripe_product_id_snapshot <> p_product OR p_quantity <> 1
     OR p_intent = '' OR p_session = ''
     OR p_charge = '' OR p_charge_intent = '' OR p_charge_account = ''
     OR p_charge_intent IS NULL OR p_charge_account IS NULL OR p_charge IS NULL
     OR p_session_status IS NULL OR p_session_payment IS NULL
     OR p_intent_status IS NULL OR p_received IS NULL
     OR p_charge_environment IS NULL
     OR p_charge_amount IS NULL OR p_captured_amount IS NULL
     OR p_refunded IS NULL OR p_capturable IS NULL OR p_captured IS NULL
     OR p_charge_currency IS NULL OR p_disputed IS NULL
     OR p_charge_amount < 0 OR p_captured_amount < 0 OR p_refunded < 0
     OR p_capturable < 0
     OR (p_state IN ('pending_delivery','ready') AND (p_paid_at IS NULL OR p_success_event=''))
     OR (p_state='ready' AND p_reason <> '')
     OR (p_state IN ('review','pending_delivery') AND p_reason = '')
     OR (p_paid_at IS NOT NULL AND p_paid_at > now() + interval '5 minutes')
     OR (p_event IS NOT NULL AND NOT EXISTS (
          SELECT 1 FROM public.store_paymentproviderevent e
          WHERE e.id=p_event AND e.external_object_id=p_session
            AND e.provider_account_id=p_account AND e.environment=p_environment
            AND e.state='pending_reconciliation'
            AND (e.attempt_id IS NULL OR e.attempt_id=p_attempt))) THEN
    RAISE EXCEPTION 'B-03D: async verification does not match checkout';
  END IF;
  IF p_state='ready' AND (
       p_session_status <> 'complete' OR p_session_payment <> 'paid'
       OR p_intent_status <> 'succeeded' OR p_received <> p_amount
       OR p_capturable <> 0 OR p_charge_intent <> p_intent
       OR p_charge_account <> p_account OR p_captured IS DISTINCT FROM true
       OR p_charge_environment <> p_environment
       OR p_charge_amount <> p_amount OR p_captured_amount <> p_amount
       OR p_charge_currency <> p_currency OR p_refunded <> 0
       OR p_disputed IS DISTINCT FROM false) THEN
    RAISE EXCEPTION 'B-03D: async capture evidence is not conforming';
  END IF;
  SELECT * INTO v_existing FROM public.store_financialverification
    WHERE source_key=p_key FOR UPDATE;
  IF v_existing.id IS NOT NULL THEN
    IF v_existing.order_id <> p_order OR v_existing.attempt_id <> p_attempt
       OR v_existing.provider_account_id IS DISTINCT FROM p_account
       OR v_existing.environment IS DISTINCT FROM p_environment
       OR v_existing.session_id <> p_session OR v_existing.payment_intent_id <> p_intent
       OR v_existing.success_event_id <> p_success_event
       OR v_existing.paid_at IS DISTINCT FROM p_paid_at
       OR v_existing.provider_event_id IS DISTINCT FROM p_event
       OR v_existing.amount_minor IS DISTINCT FROM p_amount
       OR v_existing.currency IS DISTINCT FROM p_currency
       OR v_existing.price_id IS DISTINCT FROM p_price
       OR v_existing.product_id IS DISTINCT FROM p_product
       OR v_existing.quantity IS DISTINCT FROM p_quantity
       OR v_existing.reason_code IS DISTINCT FROM p_reason
       OR v_existing.capture_method IS DISTINCT FROM 'automatic_async'
       OR v_existing.session_status IS DISTINCT FROM p_session_status
       OR v_existing.session_payment_status IS DISTINCT FROM p_session_payment
       OR v_existing.intent_status IS DISTINCT FROM p_intent_status
       OR v_existing.intent_amount_received IS DISTINCT FROM p_received
       OR v_existing.amount_capturable IS DISTINCT FROM p_capturable
       OR v_existing.charge_id IS DISTINCT FROM p_charge
       OR v_existing.charge_payment_intent_id IS DISTINCT FROM p_charge_intent
       OR v_existing.charge_account_id IS DISTINCT FROM p_charge_account
       OR v_existing.charge_environment IS DISTINCT FROM p_charge_environment
       OR v_existing.charge_captured IS DISTINCT FROM p_captured
       OR v_existing.charge_amount_minor IS DISTINCT FROM p_charge_amount
       OR v_existing.charge_amount_captured IS DISTINCT FROM p_captured_amount
       OR v_existing.charge_currency IS DISTINCT FROM p_charge_currency
       OR v_existing.charge_amount_refunded IS DISTINCT FROM p_refunded
       OR v_existing.charge_disputed IS DISTINCT FROM p_disputed
       OR NOT (v_existing.state=p_state OR
               (p_state='ready' AND v_existing.state='applied')) THEN
      RAISE EXCEPTION 'B-03D: conflicting async verification key';
    END IF;
    RETURN v_existing.id;
  END IF;
  INSERT INTO public.store_financialverification
    (source_key, order_id, attempt_id, provider_event_id, provider_account_id,
     environment, session_id, payment_intent_id, success_event_id, paid_at,
     paid_at_source, amount_minor, currency, price_id, product_id, quantity, state,
     reason_code, checked_at, capture_method, session_status,
     session_payment_status, intent_status, intent_amount_received,
     amount_capturable, charge_id, charge_payment_intent_id,
     charge_account_id, charge_environment, charge_captured, charge_amount_minor,
     charge_amount_captured, charge_currency, charge_amount_refunded, charge_disputed)
  VALUES (p_key, p_order, p_attempt, p_event, p_account, p_environment,
     p_session, p_intent, p_success_event, p_paid_at,
     CASE WHEN p_paid_at IS NULL THEN '' ELSE 'stripe_pi_succeeded_event_created' END,
     p_amount, p_currency, p_price, p_product, p_quantity, p_state, p_reason, now(),
     'automatic_async', p_session_status, p_session_payment, p_intent_status,
     p_received, p_capturable, p_charge, p_charge_intent,
     p_charge_account, p_charge_environment, p_captured,
     p_charge_amount, p_captured_amount, p_charge_currency, p_refunded, p_disputed)
     RETURNING id INTO v_id;
  INSERT INTO public.store_orderauditevent
    (order_id, attempt_id, operation_id, subject, actor, actor_ref,
     action, from_state, to_state, reason, correlation_id, occurred_at)
  VALUES (p_order, p_attempt, gen_random_uuid(), 'attempt', 'system',
     'finance_test', 'financial_verification', '', p_state, p_reason, p_key, now());
  RETURN v_id;
END $$;
"""

CAPTURE_GUARD = """     OR (v_check.capture_method = 'automatic_async' AND (
          v_check.session_status IS DISTINCT FROM 'complete'
          OR v_check.session_payment_status IS DISTINCT FROM 'paid'
          OR v_check.intent_status IS DISTINCT FROM 'succeeded'
          OR v_check.intent_amount_received IS DISTINCT FROM v_check.amount_minor
          OR v_check.amount_capturable IS DISTINCT FROM 0
          OR v_check.charge_id IS NULL OR v_check.charge_id = ''
          OR v_check.charge_payment_intent_id IS DISTINCT FROM v_check.payment_intent_id
          OR v_check.charge_account_id IS DISTINCT FROM v_check.provider_account_id
          OR v_check.charge_environment IS DISTINCT FROM v_check.environment
          OR v_check.charge_captured IS DISTINCT FROM true
          OR v_check.charge_amount_minor IS DISTINCT FROM v_check.amount_minor
          OR v_check.charge_amount_captured IS DISTINCT FROM v_check.amount_minor
          OR v_check.charge_currency IS DISTINCT FROM v_check.currency
          OR v_check.charge_amount_refunded IS DISTINCT FROM 0
          OR v_check.charge_disputed IS DISTINCT FROM false))
"""

FINANCIAL_CONFLICT_GUARD = """  IF EXISTS (
    SELECT 1 FROM public.store_financialverification issue
    WHERE issue.order_id=v_order.id AND issue.attempt_id=v_attempt.id
      AND issue.session_id=v_check.session_id AND issue.state='review'
      AND issue.reason_code IN (
        'capture_method_mismatch','amount_received_mismatch',
        'provider_purchase_mismatch','charge_correlation_mismatch',
        'charge_terms_mismatch','charge_refunded_or_disputed',
        'amount_capturable_mismatch','charge_not_captured',
        'charge_amount_mismatch','capture_evidence_changed')
  ) THEN
    RAISE EXCEPTION 'B-03D: financial contradiction requires review';
  END IF;
"""

NEW_FIELDS = ('capture_method', 'session_status', 'session_payment_status',
              'intent_status', 'intent_amount_received', 'amount_capturable', 'charge_id',
              'charge_payment_intent_id', 'charge_account_id', 'charge_environment',
              'charge_captured', 'charge_amount_minor',
              'charge_amount_captured', 'charge_currency', 'charge_amount_refunded',
              'charge_disputed')


def _function(cursor, signature):
    cursor.execute('SELECT pg_get_functiondef(%s::regprocedure)', (signature,))
    return cursor.fetchone()[0]


def _replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError(f'BL-02A: unexpected SQL function layout: {old[:35]}')
    return source.replace(old, new, 1)


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(ASYNC_RECORD)
        cursor.execute(f'ALTER FUNCTION {ASYNC_SIGNATURE} OWNER TO mp_b03d_owner')
        cursor.execute(f'REVOKE ALL ON FUNCTION {ASYNC_SIGNATURE} FROM PUBLIC')
        cursor.execute(f'GRANT EXECUTE ON FUNCTION {ASYNC_SIGNATURE} TO mp_b03d_executor_test')
        verification_guard = _function(cursor, 'public.store_b03d_verification_guard()')
        for prefix in ('NEW', 'OLD'):
            verification_guard = _replace_once(
                verification_guard, f'{prefix}.reason_code, {prefix}.checked_at)',
                f'{prefix}.reason_code, {prefix}.checked_at, '
                + ', '.join(f'{prefix}.{field}' for field in NEW_FIELDS) + ')')
        cursor.execute(verification_guard)
        confirm = _function(cursor, 'public.store_b03d_confirm(bigint)')
        confirm = _replace_once(confirm,
            "     OR v_order.file_key_snapshot='' OR v_order.file_revision_snapshot=''",
            CAPTURE_GUARD + "     OR v_order.file_key_snapshot='' OR v_order.file_revision_snapshot=''")
        confirm = _replace_once(confirm,
            "  IF v_check.state <> 'ready' OR v_check.reason_code <> ''",
            FINANCIAL_CONFLICT_GUARD +
            "  IF v_check.state <> 'ready' OR v_check.reason_code <> ''")
        cursor.execute(confirm)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT EXISTS(SELECT 1 FROM public.store_financialverification "
                       "WHERE capture_method IS NOT NULL)")
        if cursor.fetchone()[0]:
            raise RuntimeError('BL-02A: async evidence exists; preserve it and suspend grants')
        confirm = _function(cursor, 'public.store_b03d_confirm(bigint)')
        confirm = _replace_once(confirm, FINANCIAL_CONFLICT_GUARD, '')
        confirm = _replace_once(confirm, CAPTURE_GUARD, '')
        cursor.execute(confirm)
        verification_guard = _function(cursor, 'public.store_b03d_verification_guard()')
        for prefix in ('NEW', 'OLD'):
            verification_guard = _replace_once(
                verification_guard, f'{prefix}.reason_code, {prefix}.checked_at, '
                + ', '.join(f'{prefix}.{field}' for field in NEW_FIELDS) + ')',
                f'{prefix}.reason_code, {prefix}.checked_at)')
        cursor.execute(verification_guard)
        cursor.execute(f'DROP FUNCTION {ASYNC_SIGNATURE}')


class Migration(migrations.Migration):
    dependencies = [('store', '0021_recovery_outbox')]
    operations = [
        *[migrations.AddField('financialverification', field,
                              models.CharField(max_length=24, null=True, blank=True)
                              if field == 'capture_method' else
                              models.CharField(max_length=20, null=True, blank=True)
                              if field in ('session_status', 'session_payment_status',
                                           'intent_status') else
                              models.CharField(max_length=255, null=True, blank=True)
                              if field in ('charge_id', 'charge_payment_intent_id') else
                              models.CharField(max_length=100, null=True, blank=True)
                              if field == 'charge_account_id' else
                              models.CharField(max_length=4, null=True, blank=True)
                              if field == 'charge_environment' else
                              models.CharField(max_length=3, null=True, blank=True)
                              if field == 'charge_currency' else
                              models.BooleanField(null=True, blank=True)
                              if field in ('charge_captured', 'charge_disputed') else
                              models.PositiveBigIntegerField(null=True, blank=True))
          for field in NEW_FIELDS],
        migrations.AddConstraint('financialverification',
            models.CheckConstraint(condition=Q(capture_method__isnull=True) |
                                   Q(capture_method='automatic_async'),
                                   name='store_fin_capture_method')),
        migrations.RunPython(install, uninstall),
    ]
