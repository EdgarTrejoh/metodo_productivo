"""Restricted PostgreSQL operations installed by migration 0023.

Kept separate from the migration's Django state for reviewability. This module
does not change historical migration files or perform work on import.
"""

CASE_GUARD = """
CREATE OR REPLACE FUNCTION public.store_bl02_case_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE v_finance boolean;
BEGIN
  v_finance := pg_has_role(session_user, 'mp_b03d_executor_test', 'member');
  IF TG_OP='DELETE' THEN
    RAISE EXCEPTION 'BL-02: investigation history is durable';
  END IF;
  IF TG_OP='INSERT' THEN
    IF NEW.reason_code !~ '^[a-z0-9_]{1,80}$'
       OR NEW.result_code !~ '^[a-z0-9_]{0,80}$' THEN
      RAISE EXCEPTION 'BL-02: invalid investigation code';
    END IF;
    IF NEW.kind='hold' THEN
      PERFORM 1 FROM public.store_order WHERE id=NEW.order_id FOR UPDATE;
      IF NOT FOUND THEN RAISE EXCEPTION 'BL-02: hold requires order'; END IF;
    END IF;
    IF NOT (current_user='mp_b03d_owner' AND v_finance) THEN
      IF NEW.kind NOT IN ('investigate','hold') OR NEW.state <> 'requested'
         OR NEW.requested_by_id IS NULL OR NEW.result_code <> ''
         OR NEW.claimed_at IS NOT NULL OR NEW.lease_until IS NOT NULL
         OR NEW.finished_at IS NOT NULL OR NEW.retry_count <> 0
         OR NEW.original_verification_id IS NOT NULL
         OR NEW.result_verification_id IS NOT NULL
         OR NEW.hold_active IS DISTINCT FROM (NEW.kind='hold') THEN
        RAISE EXCEPTION 'BL-02: unauthorized investigation request';
      END IF;
    END IF;
    RETURN NEW;
  END IF;
  IF NOT (current_user='mp_b03d_owner' AND v_finance)
     OR ROW(NEW.request_key,NEW.kind,NEW.order_id,NEW.provider_event_id,
            NEW.original_verification_id,
            NEW.requested_by_id,NEW.reason_code,NEW.requested_at)
        IS DISTINCT FROM ROW(OLD.request_key,OLD.kind,OLD.order_id,
            OLD.provider_event_id,OLD.original_verification_id,
            OLD.requested_by_id,OLD.reason_code,
            OLD.requested_at) THEN
    RAISE EXCEPTION 'BL-02: investigation identity is immutable';
  END IF;
  IF OLD.kind IN ('resolution','incident') THEN
    RAISE EXCEPTION 'BL-02: financial decision is immutable';
  END IF;
  IF OLD.kind='hold' THEN
    PERFORM 1 FROM public.store_order WHERE id=OLD.order_id FOR UPDATE;
    IF NOT OLD.hold_active OR NEW.hold_active
       OR NEW.state <> 'completed' OR NEW.finished_at IS NULL
       OR NEW.result_code !~ '^[a-z0-9_]{1,80}$' THEN
      RAISE EXCEPTION 'BL-02: invalid hold release';
    END IF;
  ELSIF NEW.hold_active OR NEW.state NOT IN ('claimed','pending','review','completed')
        OR (OLD.state NOT IN ('requested','claimed','pending') ) THEN
    RAISE EXCEPTION 'BL-02: invalid investigation transition';
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS store_bl02_case_guard_trg ON public.store_financialinvestigation;
CREATE TRIGGER store_bl02_case_guard_trg BEFORE INSERT OR UPDATE OR DELETE
ON public.store_financialinvestigation FOR EACH ROW
EXECUTE FUNCTION public.store_bl02_case_guard();
"""

OBSERVATION_GUARD = """
CREATE OR REPLACE FUNCTION public.store_bl02_observation_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
  IF TG_OP <> 'INSERT' OR NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR current_user <> 'mp_b03d_owner' THEN
    RAISE EXCEPTION 'BL-02: investigation observation is immutable';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER store_bl02_observation_guard_trg BEFORE INSERT OR UPDATE OR DELETE
ON public.store_financialinvestigationobservation FOR EACH ROW
EXECUTE FUNCTION public.store_bl02_observation_guard();
"""


REQUERY_AUDIT_GUARD = """
CREATE OR REPLACE FUNCTION public.store_bl02_requery_audit_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
  IF NEW.action='late_event_requery' AND (
       current_user<>'mp_b03d_owner'
       OR NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
       OR NEW.actor_ref !~ '^event:[0-9]+$'
       OR NOT EXISTS (
         SELECT 1 FROM public.store_paymentproviderevent e
         WHERE e.id=substring(NEW.actor_ref FROM 7)::bigint
           AND e.order_id=NEW.order_id AND e.attempt_id=NEW.attempt_id)) THEN
    RAISE EXCEPTION 'BL-02: unauthorized requery audit';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER store_bl02_requery_audit_guard_trg BEFORE INSERT
ON public.store_orderauditevent FOR EACH ROW
EXECUTE FUNCTION public.store_bl02_requery_audit_guard();
"""


RESTRICTED = """
CREATE OR REPLACE FUNCTION public.store_bl02_release_hold(p_hold bigint, p_reason text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order bigint; v_hold public.store_financialinvestigation%ROWTYPE;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR p_reason !~ '^[a-z0-9_]{1,80}$' THEN
    RAISE EXCEPTION 'BL-02: unauthorized hold release';
  END IF;
  SELECT order_id INTO v_order FROM public.store_financialinvestigation WHERE id=p_hold;
  PERFORM 1 FROM public.store_order WHERE id=v_order FOR UPDATE;
  SELECT * INTO v_hold FROM public.store_financialinvestigation WHERE id=p_hold FOR UPDATE;
  IF v_hold.kind <> 'hold' OR NOT v_hold.hold_active OR v_hold.order_id <> v_order THEN
    RAISE EXCEPTION 'BL-02: hold is not active';
  END IF;
  UPDATE public.store_financialinvestigation SET hold_active=false,
      state='completed',result_code=p_reason,finished_at=now() WHERE id=p_hold;
  INSERT INTO public.store_orderauditevent
    (order_id,attempt_id,operation_id,subject,actor,actor_ref,action,
     from_state,to_state,reason,correlation_id,occurred_at)
  VALUES (v_order,NULL,gen_random_uuid(),'order','system','finance_test',
          'financial_hold_released','active','released',p_reason,v_hold.request_key,now());
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02_resolve_conflict(
  p_issue bigint,p_ready bigint,p_key uuid) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order bigint; v_attempt bigint;
        v_issue public.store_financialverification%ROWTYPE;
        v_ready public.store_financialverification%ROWTYPE;
        v_id bigint; v_created boolean;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member') THEN
    RAISE EXCEPTION 'BL-02: unauthorized conflict resolution';
  END IF;
  SELECT order_id,attempt_id INTO v_order,v_attempt
    FROM public.store_financialverification WHERE id=p_issue;
  PERFORM 1 FROM public.store_order WHERE id=v_order FOR UPDATE;
  PERFORM 1 FROM public.store_paymentattempt WHERE id=v_attempt FOR UPDATE;
  PERFORM 1 FROM public.store_checkoutrequest WHERE attempt_id=v_attempt FOR UPDATE;
  SELECT * INTO v_issue FROM public.store_financialverification WHERE id=p_issue FOR UPDATE;
  SELECT * INTO v_ready FROM public.store_financialverification WHERE id=p_ready FOR UPDATE;
  IF v_issue.id IS NULL OR v_ready.id IS NULL OR v_issue.state <> 'review'
     OR v_ready.state <> 'ready' OR v_ready.reason_code <> ''
     OR v_issue.id=v_ready.id OR v_issue.order_id <> v_ready.order_id
     OR v_issue.attempt_id <> v_ready.attempt_id
     OR v_issue.provider_account_id <> v_ready.provider_account_id
     OR v_issue.environment <> v_ready.environment
     OR v_issue.session_id <> v_ready.session_id
     OR v_issue.checked_at >= v_ready.checked_at
     OR v_issue.amount_minor <> v_ready.amount_minor
     OR v_issue.currency <> v_ready.currency
     OR v_issue.price_id <> v_ready.price_id
     OR v_issue.product_id <> v_ready.product_id
     OR v_issue.quantity <> v_ready.quantity
     OR (v_issue.payment_intent_id NOT IN ('','unverified')
         AND v_issue.payment_intent_id <> v_ready.payment_intent_id)
     OR v_issue.reason_code NOT IN
       ('capture_or_received_mismatch','capture_method_mismatch',
        'amount_received_mismatch','provider_response_invalid',
        'provider_object_missing','payment_status_mismatch')
     OR EXISTS (SELECT 1 FROM public.store_paymentproviderevent e
        WHERE e.state='contradiction' AND e.provider_account_id=v_ready.provider_account_id
          AND e.environment=v_ready.environment
          AND (e.attempt_id=v_attempt OR e.external_object_id=v_ready.session_id)) THEN
    RAISE EXCEPTION 'BL-02: conflict evidence is insufficient';
  END IF;
  INSERT INTO public.store_financialinvestigation
    (request_key,kind,state,order_id,provider_event_id,original_verification_id,
     result_verification_id,requested_by_id,reason_code,result_code,hold_active,
     requested_at,finished_at,retry_count)
  VALUES (p_key,'resolution','completed',v_order,NULL,p_issue,p_ready,NULL,
          'new_authenticated_evidence','resolved',false,now(),now(),0)
  ON CONFLICT (request_key) DO NOTHING RETURNING id INTO v_id;
  v_created := v_id IS NOT NULL;
  IF v_id IS NULL THEN
    SELECT id INTO v_id FROM public.store_financialinvestigation
      WHERE request_key=p_key AND kind='resolution' AND order_id=v_order
        AND original_verification_id=p_issue AND result_verification_id=p_ready;
    IF v_id IS NULL THEN RAISE EXCEPTION 'BL-02: conflicting resolution key'; END IF;
  END IF;
  IF v_created THEN
  INSERT INTO public.store_orderauditevent
    (order_id,attempt_id,operation_id,subject,actor,actor_ref,action,
     from_state,to_state,reason,correlation_id,occurred_at)
  VALUES (v_order,v_attempt,gen_random_uuid(),'attempt','system','finance_test',
          'financial_conflict_resolved','review','ready',v_issue.reason_code,p_key,now())
  ;
  END IF;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02_record_incident(
  p_order bigint,p_verification bigint,p_event bigint,p_key uuid,p_code text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order public.store_order%ROWTYPE; v_check public.store_financialverification%ROWTYPE;
        v_id bigint;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR p_code !~ '^[a-z0-9_]{1,80}$' THEN
    RAISE EXCEPTION 'BL-02: unauthorized incident';
  END IF;
  SELECT * INTO v_order FROM public.store_order WHERE id=p_order FOR UPDATE;
  SELECT * INTO v_check FROM public.store_financialverification
    WHERE id=p_verification FOR UPDATE;
  IF v_order.state <> 'paid' OR v_check.order_id <> p_order
     OR v_check.state <> 'applied'
     OR (p_event IS NOT NULL AND NOT EXISTS (
       SELECT 1 FROM public.store_paymentproviderevent e
       WHERE e.id=p_event AND e.order_id=p_order)) THEN
    RAISE EXCEPTION 'BL-02: incident does not match applied purchase';
  END IF;
  INSERT INTO public.store_financialinvestigation
    (request_key,kind,state,order_id,provider_event_id,result_verification_id,
     reason_code,result_code,hold_active,requested_at,finished_at,retry_count)
  VALUES (p_key,'incident','review',p_order,p_event,p_verification,
          p_code,'observed',false,now(),now(),0)
  ON CONFLICT (request_key) DO NOTHING RETURNING id INTO v_id;
  IF v_id IS NULL THEN
    SELECT id INTO v_id FROM public.store_financialinvestigation
      WHERE request_key=p_key AND kind='incident' AND order_id=p_order
        AND result_verification_id=p_verification AND reason_code=p_code;
    IF v_id IS NULL THEN RAISE EXCEPTION 'BL-02: conflicting incident key'; END IF;
  END IF;
  RETURN v_id;
END $$;
"""


OPERATIONS = """
CREATE OR REPLACE FUNCTION public.store_bl02_claim_investigation(p_id bigint)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_case public.store_financialinvestigation%ROWTYPE;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member') THEN
    RAISE EXCEPTION 'BL-02: unauthorized investigation claim';
  END IF;
  SELECT * INTO v_case FROM public.store_financialinvestigation WHERE id=p_id FOR UPDATE;
  IF v_case.kind <> 'investigate' OR NOT (
       v_case.state='requested' OR
       (v_case.state='pending' AND v_case.claimed_at < now()-interval '1 minute') OR
       (v_case.state='claimed' AND v_case.lease_until < now())) THEN
    RETURN NULL;
  END IF;
  UPDATE public.store_financialinvestigation SET state='claimed',
    claimed_at=now(),lease_until=now()+interval '2 minutes',
    retry_count=retry_count+1 WHERE id=p_id;
  RETURN v_case.retry_count + 1;
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02_finish_investigation(
  p_id bigint,p_claim bigint,p_state text,p_result text,p_verification bigint)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_case public.store_financialinvestigation%ROWTYPE;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR p_state NOT IN ('pending','review','completed')
     OR p_result !~ '^[a-z0-9_]{1,80}$' THEN
    RAISE EXCEPTION 'BL-02: unauthorized investigation result';
  END IF;
  SELECT * INTO v_case FROM public.store_financialinvestigation WHERE id=p_id FOR UPDATE;
  IF v_case.state <> 'claimed' OR v_case.retry_count <> p_claim
     OR p_claim IS NULL OR v_case.lease_until <= now()
     OR (p_verification IS NOT NULL AND NOT EXISTS (
       SELECT 1 FROM public.store_financialverification f
       LEFT JOIN public.store_paymentproviderevent e
         ON e.id=v_case.provider_event_id
       WHERE f.id=p_verification AND (
         (v_case.order_id IS NOT NULL AND f.order_id=v_case.order_id)
         OR (v_case.order_id IS NULL AND v_case.provider_event_id IS NOT NULL
             AND e.order_id=f.order_id AND e.attempt_id=f.attempt_id
             AND e.provider_account_id=f.provider_account_id
             AND e.environment=f.environment
             AND e.external_object_id=f.session_id
             AND (e.claimed_payment_intent_id=''
                  OR e.claimed_payment_intent_id=f.payment_intent_id))
       ))) THEN
    RAISE EXCEPTION 'BL-02: investigation claim is not current';
  END IF;
  UPDATE public.store_financialinvestigation SET state=p_state,
    result_code=p_result,result_verification_id=p_verification,
    lease_until=NULL,finished_at=CASE WHEN p_state='pending' THEN NULL ELSE now() END
    WHERE id=p_id;
  INSERT INTO public.store_financialinvestigationobservation
    (investigation_id,attempt_number,state,result_code,verification_id,observed_at)
  VALUES (p_id,p_claim,p_state,p_result,p_verification,now());
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02_record_requery(
  p_event bigint,p_applied bigint,p_identity_key uuid,p_digest text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order bigint; v_attempt bigint; v_id bigint;
        v_check public.store_financialverification%ROWTYPE;
        v_event public.store_paymentproviderevent%ROWTYPE;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR p_digest !~ '^[0-9a-f]{64}$' THEN
    RAISE EXCEPTION 'BL-02: unauthorized financial requery';
  END IF;
  SELECT order_id,attempt_id INTO v_order,v_attempt
    FROM public.store_financialverification WHERE id=p_applied;
  PERFORM 1 FROM public.store_order WHERE id=v_order FOR UPDATE;
  PERFORM 1 FROM public.store_paymentattempt WHERE id=v_attempt FOR UPDATE;
  PERFORM 1 FROM public.store_checkoutrequest WHERE attempt_id=v_attempt FOR UPDATE;
  SELECT * INTO v_check FROM public.store_financialverification
    WHERE id=p_applied FOR UPDATE;
  SELECT * INTO v_event FROM public.store_paymentproviderevent
    WHERE id=p_event FOR UPDATE;
  IF v_check.state<>'applied' OR v_event.state NOT IN
       ('pending_reconciliation','corroborated')
     OR v_event.order_id<>v_order OR v_event.attempt_id<>v_attempt
     OR v_event.provider_account_id<>v_check.provider_account_id
     OR v_event.environment<>v_check.environment
     OR v_event.external_object_id<>v_check.session_id
     OR NOT EXISTS (
       SELECT 1 FROM public.store_checkoutdeliveryidentity i
       JOIN public.store_order o ON o.id=v_order
       WHERE i.observation_key=p_identity_key AND i.verification_id=p_applied
         AND i.result='valid' AND i.email=o.buyer_email
         AND i.observed_at>=v_event.received_at) THEN
    RAISE EXCEPTION 'BL-02: financial requery is not correlated';
  END IF;
  SELECT id INTO v_id FROM public.store_orderauditevent
    WHERE order_id=v_order AND attempt_id=v_attempt
      AND action='late_event_requery' AND correlation_id=p_identity_key
      AND actor_ref='event:' || p_event::text
      AND reason=p_digest AND occurred_at>=v_event.received_at
    ORDER BY id LIMIT 1;
  IF v_id IS NULL THEN
    IF v_event.state='corroborated' THEN
      RAISE EXCEPTION 'BL-02: corroborated event has no matching requery';
    END IF;
    INSERT INTO public.store_orderauditevent
      (order_id,attempt_id,operation_id,subject,actor,actor_ref,action,
       from_state,to_state,reason,correlation_id,occurred_at)
    VALUES (v_order,v_attempt,gen_random_uuid(),'attempt','system',
            'event:' || p_event::text,
            'late_event_requery','applied','corroboration_ready',p_digest,
            p_identity_key,now()) RETURNING id INTO v_id;
  END IF;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02_corrob_event(
  p_event bigint,p_applied bigint,p_identity_key uuid,p_requery bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order bigint; v_attempt bigint;
        v_check public.store_financialverification%ROWTYPE;
        v_event public.store_paymentproviderevent%ROWTYPE;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member') THEN
    RAISE EXCEPTION 'BL-02: unauthorized event corroboration';
  END IF;
  SELECT order_id,attempt_id INTO v_order,v_attempt
    FROM public.store_financialverification WHERE id=p_applied;
  PERFORM 1 FROM public.store_order WHERE id=v_order FOR UPDATE;
  PERFORM 1 FROM public.store_paymentattempt WHERE id=v_attempt FOR UPDATE;
  PERFORM 1 FROM public.store_checkoutrequest WHERE attempt_id=v_attempt FOR UPDATE;
  SELECT * INTO v_check FROM public.store_financialverification
    WHERE id=p_applied FOR UPDATE;
  SELECT * INTO v_event FROM public.store_paymentproviderevent
    WHERE id=p_event FOR UPDATE;
  IF v_event.state='corroborated' THEN
    RETURN v_check.state='applied' AND v_event.order_id=v_order
       AND v_event.attempt_id=v_attempt AND EXISTS (
         SELECT 1 FROM public.store_checkoutdeliveryidentity i
         WHERE i.observation_key=p_identity_key AND i.verification_id=v_check.id
           AND i.result='valid' AND i.observed_at>=v_event.received_at)
       AND EXISTS (
         SELECT 1 FROM public.store_orderauditevent a
         WHERE a.id=p_requery AND a.order_id=v_order AND a.attempt_id=v_attempt
           AND a.action='late_event_requery' AND a.correlation_id=p_identity_key
           AND a.actor_ref='event:' || p_event::text
           AND a.occurred_at>=v_event.received_at);
  END IF;
  IF v_check.state <> 'applied' OR v_event.state <> 'pending_reconciliation'
     OR v_event.event_type NOT IN
       ('checkout.session.completed','checkout.session.async_payment_succeeded')
     OR v_event.order_id <> v_order OR v_event.attempt_id <> v_attempt
     OR v_event.provider_account_id <> v_check.provider_account_id
     OR v_event.environment <> v_check.environment
     OR v_event.external_object_id <> v_check.session_id
     OR (v_event.claimed_operation_id IS NOT NULL AND v_event.claimed_operation_id <>
         (SELECT operation_id FROM public.store_paymentattempt WHERE id=v_attempt))
     OR (v_event.claimed_order_public_id IS NOT NULL AND v_event.claimed_order_public_id <>
         (SELECT public_id FROM public.store_order WHERE id=v_order))
     OR (v_event.claimed_payment_intent_id <> ''
         AND v_event.claimed_payment_intent_id <> v_check.payment_intent_id)
     OR (v_event.claimed_amount_minor IS NOT NULL
         AND v_event.claimed_amount_minor <> v_check.amount_minor)
     OR (v_event.claimed_currency <> '' AND v_event.claimed_currency <> v_check.currency)
     OR (v_event.claimed_payment_status <> '' AND v_event.claimed_payment_status <> 'paid')
     OR NOT EXISTS (
       SELECT 1 FROM public.store_checkoutdeliveryidentity i
       JOIN public.store_order o ON o.id=v_order
       WHERE i.observation_key=p_identity_key AND i.verification_id=v_check.id
         AND i.result='valid' AND i.email=o.buyer_email
         AND i.observed_at>=v_event.received_at)
     OR NOT EXISTS (
       SELECT 1 FROM public.store_orderauditevent a
       WHERE a.id=p_requery AND a.order_id=v_order AND a.attempt_id=v_attempt
         AND a.action='late_event_requery' AND a.correlation_id=p_identity_key
         AND a.actor_ref='event:' || p_event::text
         AND a.occurred_at>=v_event.received_at
         AND a.reason ~ '^[0-9a-f]{64}$')
     OR EXISTS (
       SELECT 1 FROM public.store_checkoutdeliveryidentity i
       JOIN public.store_financialverification f ON f.id=i.verification_id
       WHERE f.order_id=v_order AND f.attempt_id=v_attempt
         AND f.provider_account_id=v_check.provider_account_id
         AND f.environment=v_check.environment
         AND f.session_id=v_check.session_id
         AND f.payment_intent_id=v_check.payment_intent_id
         AND i.result<>'valid')
     OR NOT EXISTS (SELECT 1 FROM public.store_deliveryentitlement d
         WHERE d.order_id=v_order AND d.source_attempt_id=v_attempt
           AND d.paid_at=v_check.paid_at) THEN
    RAISE EXCEPTION 'BL-02: event does not corroborate applied payment';
  END IF;
  UPDATE public.store_paymentproviderevent SET state='corroborated',
    reason_code='late_correlated',processed_at=now() WHERE id=p_event;
  INSERT INTO public.store_orderauditevent
    (order_id,attempt_id,operation_id,subject,actor,actor_ref,action,
     from_state,to_state,reason,correlation_id,occurred_at)
  VALUES (v_order,v_attempt,gen_random_uuid(),'attempt','system','finance_test',
          'late_event_corroborated','pending','corroborated','late_correlated',
          v_check.source_key,now());
  RETURN true;
END $$;
"""


FINANCIAL_GUARD_0023 = """  IF EXISTS (
    SELECT 1 FROM public.store_financialinvestigation hold_case
    WHERE hold_case.order_id=v_order.id AND hold_case.kind='hold'
      AND hold_case.hold_active
  ) THEN
    RAISE EXCEPTION 'BL-02: financial operation reserved';
  END IF;
  IF EXISTS (
    SELECT 1 FROM public.store_financialverification issue
    WHERE issue.order_id=v_order.id AND issue.attempt_id=v_attempt.id
      AND issue.session_id=v_check.session_id AND issue.state='review'
      AND issue.reason_code IN (
        'capture_or_received_mismatch','provider_response_invalid',
        'provider_object_missing','provider_account_or_environment',
        'provider_purchase_mismatch','payment_status_mismatch',
        'capture_method_mismatch','amount_received_mismatch',
        'multiple_success_events','success_event_mismatch',
        'webhook_evidence_mismatch','unresolved_contradiction',
        'charge_correlation_mismatch','charge_terms_mismatch',
        'charge_refunded_or_disputed','amount_capturable_mismatch',
        'charge_not_captured','charge_amount_mismatch',
        'capture_evidence_changed')
      AND NOT EXISTS (
        SELECT 1 FROM public.store_financialinvestigation resolution
        WHERE resolution.kind='resolution' AND resolution.state='completed'
          AND resolution.result_code='resolved'
          AND resolution.order_id=v_order.id
          AND resolution.original_verification_id=issue.id
          AND resolution.result_verification_id=v_check.id)
  ) THEN
    RAISE EXCEPTION 'B-03D: financial contradiction requires review';
  END IF;
"""


def _function(cursor, signature):
    cursor.execute('SELECT pg_get_functiondef(%s::regprocedure)', (signature,))
    return cursor.fetchone()[0]


def _replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('BL-02: unexpected restricted function layout')
    return source.replace(old, new, 1)


def _event_guard(source, *, forward):
    old_state = "NEW.state = 'applied'" if forward else "NEW.state IN ('applied','corroborated')"
    new_state = "NEW.state IN ('applied','corroborated')" if forward else "NEW.state = 'applied'"
    source = _replace_once(source, old_state + ' OR NEW.processed_at IS NOT NULL',
                           new_state + ' OR NEW.processed_at IS NOT NULL')
    anchor = ")) OR (OLD.state = 'contradiction' AND NEW.state <> 'contradiction')"
    extra = """ ) OR (
        current_user = 'mp_b03d_owner'
        AND pg_has_role(session_user, 'mp_b03d_executor_test', 'member')
        AND OLD.state='pending_reconciliation' AND NEW.state='corroborated'
        AND OLD.processed_at IS NULL AND NEW.processed_at IS NOT NULL
        AND NEW.reason_code='late_correlated'
        AND EXISTS (
          SELECT 1 FROM public.store_financialverification f
          JOIN public.store_deliveryentitlement d ON d.order_id=f.order_id
          WHERE f.order_id=OLD.order_id AND f.attempt_id=OLD.attempt_id
            AND f.state='applied' AND f.session_id=OLD.external_object_id
            AND f.provider_account_id=OLD.provider_account_id
            AND f.environment=OLD.environment
            AND d.source_attempt_id=f.attempt_id)
       )) OR (OLD.state = 'contradiction' AND NEW.state <> 'contradiction')"""
    return (_replace_once(source, anchor, extra) if forward
            else _replace_once(source, extra, anchor))


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    from importlib import import_module
    previous = import_module('store.migrations.0022_async_capture_evidence')
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('REVOKE ALL ON public.store_financialinvestigation FROM PUBLIC')
        cursor.execute('REVOKE ALL ON SEQUENCE public.store_financialinvestigation_id_seq FROM PUBLIC')
        cursor.execute('GRANT SELECT, INSERT, UPDATE ON public.store_financialinvestigation TO mp_b03d_owner')
        cursor.execute('GRANT USAGE, SELECT ON SEQUENCE public.store_financialinvestigation_id_seq TO mp_b03d_owner')
        cursor.execute('REVOKE ALL ON public.store_financialinvestigationobservation FROM PUBLIC')
        cursor.execute('REVOKE ALL ON SEQUENCE public.store_financialinvestigationobservation_id_seq FROM PUBLIC')
        cursor.execute('GRANT SELECT, INSERT ON public.store_financialinvestigationobservation TO mp_b03d_owner')
        cursor.execute('GRANT USAGE, SELECT ON SEQUENCE public.store_financialinvestigationobservation_id_seq TO mp_b03d_owner')
        cursor.execute('GRANT SELECT ON public.store_orderauditevent TO mp_b03d_owner')
        cursor.execute(CASE_GUARD)
        cursor.execute(OBSERVATION_GUARD)
        cursor.execute(REQUERY_AUDIT_GUARD)
        cursor.execute(RESTRICTED)
        cursor.execute(OPERATIONS)
        for signature in (
            'public.store_bl02_case_guard()',
            'public.store_bl02_observation_guard()',
            'public.store_bl02_requery_audit_guard()',
            'public.store_bl02_release_hold(bigint,text)',
            'public.store_bl02_resolve_conflict(bigint,bigint,uuid)',
            'public.store_bl02_record_incident(bigint,bigint,bigint,uuid,text)',
            'public.store_bl02_claim_investigation(bigint)',
            'public.store_bl02_finish_investigation(bigint,bigint,text,text,bigint)',
            'public.store_bl02_record_requery(bigint,bigint,uuid,text)',
            'public.store_bl02_corrob_event(bigint,bigint,uuid,bigint)',
        ):
            cursor.execute(f'ALTER FUNCTION {signature} OWNER TO mp_b03d_owner')
            cursor.execute(f'REVOKE ALL ON FUNCTION {signature} FROM PUBLIC')
            if signature not in ('public.store_bl02_case_guard()',
                                 'public.store_bl02_observation_guard()',
                                 'public.store_bl02_requery_audit_guard()'):
                cursor.execute(f'GRANT EXECUTE ON FUNCTION {signature} TO mp_b03d_executor_test')
        confirm = _function(cursor, 'public.store_b03d_confirm(bigint)')
        confirm = _replace_once(confirm, previous.FINANCIAL_CONFLICT_GUARD,
                                FINANCIAL_GUARD_0023)
        cursor.execute(confirm)
        evidence = _function(cursor, 'public.store_b03c_evidence_guard()')
        cursor.execute(_event_guard(evidence, forward=True))
        cursor.execute('ALTER FUNCTION public.store_b03c_evidence_guard() OWNER TO mp_b03d_owner')
        cursor.execute('REVOKE ALL ON FUNCTION public.store_b03c_evidence_guard() FROM PUBLIC')
        cursor.execute('REVOKE ALL ON public.store_financialinvestigation FROM mpint02_web')
        cursor.execute('GRANT SELECT, INSERT ON public.store_financialinvestigation TO mpint02_web')
        cursor.execute('REVOKE ALL ON public.store_financialinvestigationobservation FROM mpint02_web')
        cursor.execute('GRANT SELECT ON public.store_financialinvestigationobservation TO mpint02_web')
        cursor.execute('GRANT USAGE, SELECT ON SEQUENCE public.store_financialinvestigation_id_seq TO mpint02_web')


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    from importlib import import_module
    previous = import_module('store.migrations.0022_async_capture_evidence')
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('SELECT EXISTS(SELECT 1 FROM public.store_financialinvestigation)')
        has_cases = cursor.fetchone()[0]
        cursor.execute("SELECT to_regclass('public.store_financialinvestigationobservation') IS NOT NULL")
        has_observation_table = cursor.fetchone()[0]
        if has_observation_table:
            cursor.execute('SELECT EXISTS(SELECT 1 FROM public.store_financialinvestigationobservation)')
            has_cases = has_cases or cursor.fetchone()[0]
        cursor.execute("SELECT EXISTS(SELECT 1 FROM public.store_paymentproviderevent "
                       "WHERE state='corroborated')")
        has_corrob = cursor.fetchone()[0]
        if has_corrob:
            raise RuntimeError('BL-02: corroborated event evidence exists; review rollback')
        if has_cases:
            raise RuntimeError('BL-02: investigation evidence exists; suspend grants and review rollback')
        confirm = _function(cursor, 'public.store_b03d_confirm(bigint)')
        cursor.execute(_replace_once(confirm, FINANCIAL_GUARD_0023,
                                     previous.FINANCIAL_CONFLICT_GUARD))
        evidence = _function(cursor, 'public.store_b03c_evidence_guard()')
        cursor.execute(_event_guard(evidence, forward=False))
        for signature in (
            'public.store_bl02_corrob_event(bigint,bigint,uuid,bigint)',
            'public.store_bl02_corrob_event(bigint,bigint,uuid)',
            'public.store_bl02_record_requery(bigint,bigint,uuid,text)',
            'public.store_bl02_finish_investigation(bigint,bigint,text,text,bigint)',
            'public.store_bl02_finish_investigation(bigint,text,text,bigint)',
            'public.store_bl02_claim_investigation(bigint)',
            'public.store_bl02_record_incident(bigint,bigint,bigint,uuid,text)',
            'public.store_bl02_resolve_conflict(bigint,bigint,uuid)',
            'public.store_bl02_release_hold(bigint,text)',
            'public.store_bl02_case_guard()',
            'public.store_bl02_observation_guard()',
            'public.store_bl02_requery_audit_guard()',
        ):
            if signature == 'public.store_bl02_case_guard()':
                cursor.execute('DROP TRIGGER store_bl02_case_guard_trg ON public.store_financialinvestigation')
            if signature == 'public.store_bl02_observation_guard()':
                cursor.execute('DROP TRIGGER IF EXISTS store_bl02_observation_guard_trg ON '
                               'public.store_financialinvestigationobservation')
                cursor.execute(f'DROP FUNCTION IF EXISTS {signature}')
            elif signature == 'public.store_bl02_requery_audit_guard()':
                cursor.execute('DROP TRIGGER IF EXISTS store_bl02_requery_audit_guard_trg '
                               'ON public.store_orderauditevent')
                cursor.execute(f'DROP FUNCTION IF EXISTS {signature}')
            else:
                cursor.execute(f'DROP FUNCTION IF EXISTS {signature}')
        cursor.execute('REVOKE SELECT ON public.store_orderauditevent FROM mp_b03d_owner')
