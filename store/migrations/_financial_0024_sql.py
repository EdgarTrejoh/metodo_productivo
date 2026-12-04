"""PostgreSQL authority for negative evidence and terminal unpaid closure."""


EVIDENCE_GUARD = """
CREATE OR REPLACE FUNCTION public.store_bl02b_evidence_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
BEGIN
  IF TG_OP='DELETE' OR current_user<>'mp_b03d_owner'
     OR NOT pg_has_role(session_user,'mp_b03d_executor_test','member') THEN
    RAISE EXCEPTION 'BL-02B: negative evidence is restricted and durable';
  END IF;
  IF TG_OP='INSERT' THEN
    IF NEW.source<>'stripe_test_authenticated' OR NEW.environment<>'test'
       OR NEW.pi_presence NOT IN ('absent','canceled','unknown','incomplete','error')
       OR NEW.result NOT IN ('observed','review') OR NEW.closed_at IS NOT NULL
       OR NEW.reason_code !~ '^[a-z0-9_]{0,80}$' THEN
      RAISE EXCEPTION 'BL-02B: invalid negative observation';
    END IF;
  ELSIF ROW(NEW.source_key,NEW.order_id,NEW.attempt_id,NEW.checkout_request_id,
            NEW.provider_account_id,NEW.environment,NEW.session_id,
            NEW.session_status,NEW.session_payment_status,NEW.pi_presence,
            NEW.payment_intent_id,NEW.intent_status,NEW.intent_amount_minor,
            NEW.intent_amount_received,NEW.intent_amount_capturable,
            NEW.intent_currency,NEW.charge_scan_complete,NEW.charge_count,
            NEW.charge_facts_sha256,NEW.amount_minor,NEW.currency,NEW.price_id,
            NEW.product_id,NEW.quantity,NEW.source,NEW.reason_code,NEW.checked_at)
       IS DISTINCT FROM
           ROW(OLD.source_key,OLD.order_id,OLD.attempt_id,OLD.checkout_request_id,
            OLD.provider_account_id,OLD.environment,OLD.session_id,
            OLD.session_status,OLD.session_payment_status,OLD.pi_presence,
            OLD.payment_intent_id,OLD.intent_status,OLD.intent_amount_minor,
            OLD.intent_amount_received,OLD.intent_amount_capturable,
            OLD.intent_currency,OLD.charge_scan_complete,OLD.charge_count,
            OLD.charge_facts_sha256,OLD.amount_minor,OLD.currency,OLD.price_id,
            OLD.product_id,OLD.quantity,OLD.source,OLD.reason_code,OLD.checked_at)
       OR OLD.result<>'observed' OR NEW.result<>'closed'
       OR OLD.closed_at IS NOT NULL OR NEW.closed_at IS NULL
       OR NOT EXISTS (SELECT 1 FROM public.store_order o
           WHERE o.id=NEW.order_id AND o.state='closed_unpaid'
             AND o.closed_at=NEW.closed_at) THEN
    RAISE EXCEPTION 'BL-02B: negative evidence is immutable';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER store_bl02b_evidence_guard_trg BEFORE INSERT OR UPDATE OR DELETE
ON public.store_checkoutclosureevidence FOR EACH ROW
EXECUTE FUNCTION public.store_bl02b_evidence_guard();
"""


RECORD_AND_CLOSE = """
CREATE OR REPLACE FUNCTION public.store_bl02b_record(
  p_key uuid,p_order bigint,p_attempt bigint,p_request bigint,
  p_account text,p_environment text,p_session text,p_session_status text,
  p_payment_status text,p_presence text,p_intent text,p_intent_status text,
  p_intent_amount bigint,p_received bigint,p_capturable bigint,p_intent_currency text,
  p_charge_scan boolean,p_charge_count integer,p_charge_digest text,
  p_amount bigint,p_currency text,p_price text,p_product text,p_quantity integer,
  p_reason text,p_result text,p_checked_at timestamptz
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order public.store_order%ROWTYPE;
        v_attempt public.store_paymentattempt%ROWTYPE;
        v_request public.store_checkoutrequest%ROWTYPE;
        v_old public.store_checkoutclosureevidence%ROWTYPE;
        v_id bigint;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR p_environment<>'test' OR p_reason !~ '^[a-z0-9_]{0,80}$'
     OR p_presence NOT IN ('absent','canceled','unknown','incomplete','error')
     OR p_result NOT IN ('observed','review')
     OR p_checked_at IS NULL OR p_checked_at>clock_timestamp()
     OR (p_result='review' AND p_reason='') THEN
    RAISE EXCEPTION 'BL-02B: unauthorized negative observation';
  END IF;
  SELECT * INTO v_order FROM public.store_order WHERE id=p_order FOR UPDATE;
  SELECT * INTO v_attempt FROM public.store_paymentattempt WHERE id=p_attempt FOR UPDATE;
  SELECT * INTO v_request FROM public.store_checkoutrequest WHERE id=p_request FOR UPDATE;
  IF v_order.id IS NULL OR v_attempt.id IS NULL OR v_request.id IS NULL
     OR v_order.state NOT IN ('awaiting_payment','closed_unpaid')
     OR v_attempt.order_id<>v_order.id OR v_request.attempt_id<>v_attempt.id
     OR v_request.state<>'bound' OR v_request.session_id<>p_session
     OR v_attempt.checkout_session_id<>p_session OR p_session=''
     OR v_attempt.provider_account_id<>p_account
     OR v_attempt.environment<>p_environment OR v_order.environment<>p_environment
     OR v_order.amount_minor<>p_amount OR v_attempt.amount_minor<>p_amount
     OR v_order.currency<>p_currency OR v_attempt.currency<>p_currency
     OR v_order.stripe_price_id_snapshot<>p_price
     OR v_order.stripe_product_id_snapshot<>p_product OR p_quantity<>1
     OR (p_presence='absent' AND (p_intent IS DISTINCT FROM '' OR p_intent_status IS DISTINCT FROM ''
          OR p_intent_amount IS NOT NULL OR p_received IS NOT NULL
          OR p_capturable IS NOT NULL OR p_intent_currency IS DISTINCT FROM ''))
     OR (p_presence='canceled' AND (p_intent IS NULL OR p_intent=''
          OR p_intent_status IS DISTINCT FROM 'canceled'
          OR p_intent_amount IS DISTINCT FROM p_amount
          OR p_intent_currency IS DISTINCT FROM p_currency))
     OR (p_presence='canceled' AND p_result='observed' AND (
          p_received IS DISTINCT FROM 0 OR p_capturable IS DISTINCT FROM 0
          OR p_charge_scan IS DISTINCT FROM true OR p_charge_count IS NULL
          OR p_charge_digest !~ '^[0-9a-f]{64}$')) THEN
    RAISE EXCEPTION 'BL-02B: negative observation does not match checkout';
  END IF;
  IF v_order.state='closed_unpaid' THEN
    SELECT id INTO v_id FROM public.store_checkoutclosureevidence
      WHERE order_id=p_order AND attempt_id=p_attempt
        AND checkout_request_id=p_request AND session_id=p_session
        AND pi_presence=p_presence AND reason_code=p_reason
        AND result='closed' ORDER BY id DESC LIMIT 1;
    IF v_id IS NULL THEN
      RAISE EXCEPTION 'BL-02B: closed operation has incompatible evidence';
    END IF;
    RETURN v_id;
  END IF;
  SELECT * INTO v_old FROM public.store_checkoutclosureevidence
    WHERE source_key=p_key FOR UPDATE;
  IF v_old.id IS NOT NULL THEN
    IF ROW(v_old.order_id,v_old.attempt_id,v_old.checkout_request_id,
           v_old.provider_account_id,v_old.environment,v_old.session_id,
           v_old.session_status,v_old.session_payment_status,v_old.pi_presence,
           v_old.payment_intent_id,v_old.intent_status,v_old.intent_amount_minor,
           v_old.intent_amount_received,v_old.intent_amount_capturable,
           v_old.intent_currency,v_old.charge_scan_complete,v_old.charge_count,
           v_old.charge_facts_sha256,v_old.amount_minor,v_old.currency,
           v_old.price_id,v_old.product_id,v_old.quantity,v_old.reason_code,
           CASE WHEN v_old.result='closed' THEN 'observed' ELSE v_old.result END)
       IS DISTINCT FROM ROW(p_order,p_attempt,p_request,p_account,p_environment,
           p_session,p_session_status,p_payment_status,p_presence,p_intent,
           p_intent_status,p_intent_amount,p_received,p_capturable,
           p_intent_currency,p_charge_scan,p_charge_count,p_charge_digest,
           p_amount,p_currency,p_price,p_product,p_quantity,p_reason,p_result) THEN
      RAISE EXCEPTION 'BL-02B: conflicting observation key';
    END IF;
    RETURN v_old.id;
  END IF;
  INSERT INTO public.store_checkoutclosureevidence
    (source_key,order_id,attempt_id,checkout_request_id,provider_account_id,
     environment,session_id,session_status,session_payment_status,pi_presence,
     payment_intent_id,intent_status,intent_amount_minor,intent_amount_received,
     intent_amount_capturable,intent_currency,charge_scan_complete,charge_count,
     charge_facts_sha256,amount_minor,currency,price_id,product_id,quantity,
     source,result,reason_code,checked_at)
  VALUES (p_key,p_order,p_attempt,p_request,p_account,p_environment,p_session,
     p_session_status,p_payment_status,p_presence,p_intent,p_intent_status,
     p_intent_amount,p_received,p_capturable,p_intent_currency,p_charge_scan,
     p_charge_count,p_charge_digest,p_amount,p_currency,p_price,p_product,p_quantity,
     'stripe_test_authenticated',p_result,p_reason,p_checked_at) RETURNING id INTO v_id;
  RETURN v_id;
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02b_close(p_evidence bigint)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order public.store_order%ROWTYPE;
        v_attempt public.store_paymentattempt%ROWTYPE;
        v_request public.store_checkoutrequest%ROWTYPE;
        v_evidence public.store_checkoutclosureevidence%ROWTYPE;
        v_order_id bigint;
        v_now timestamptz;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member') THEN
    RAISE EXCEPTION 'BL-02B: unauthorized closure';
  END IF;
  SELECT order_id INTO v_order_id FROM public.store_checkoutclosureevidence
    WHERE id=p_evidence;
  SELECT * INTO v_order FROM public.store_order WHERE id=v_order_id FOR UPDATE;
  SELECT * INTO v_attempt FROM public.store_paymentattempt
    WHERE id=(SELECT attempt_id FROM public.store_checkoutclosureevidence
              WHERE id=p_evidence) FOR UPDATE;
  SELECT * INTO v_request FROM public.store_checkoutrequest
    WHERE id=(SELECT checkout_request_id FROM public.store_checkoutclosureevidence
              WHERE id=p_evidence) FOR UPDATE;
  SELECT * INTO v_evidence FROM public.store_checkoutclosureevidence
    WHERE id=p_evidence FOR UPDATE;
  IF v_evidence.result='closed' AND v_order.state='closed_unpaid'
     AND v_attempt.state='expired' AND v_evidence.closed_at=v_order.closed_at THEN
    RETURN true;
  END IF;
  IF v_evidence.id IS NULL OR v_evidence.result<>'observed'
     OR v_evidence.source<>'stripe_test_authenticated'
     OR v_evidence.checked_at < now()-interval '5 minutes'
     OR v_evidence.checked_at > now()+interval '5 minutes'
     OR v_evidence.session_status<>'expired'
     OR v_evidence.session_payment_status<>'unpaid'
     OR NOT COALESCE((v_evidence.pi_presence='absent'
             AND v_evidence.payment_intent_id=''
             AND v_evidence.intent_status=''
             AND v_evidence.intent_amount_minor IS NULL
             AND v_evidence.intent_amount_received IS NULL
             AND v_evidence.intent_amount_capturable IS NULL
             AND v_evidence.intent_currency=''
          OR v_evidence.pi_presence='canceled'
             AND v_evidence.payment_intent_id<>''
             AND v_evidence.intent_status='canceled'
             AND v_evidence.intent_amount_minor=v_evidence.amount_minor
             AND v_evidence.intent_amount_received=0
             AND v_evidence.intent_amount_capturable=0
             AND v_evidence.intent_currency=v_evidence.currency
             AND v_evidence.charge_scan_complete
             AND v_evidence.charge_count IS NOT NULL
             AND v_evidence.charge_facts_sha256 ~ '^[0-9a-f]{64}$'),false)
     OR v_order.state<>'awaiting_payment' OR v_order.paid_at IS NOT NULL
     OR v_attempt.state<>'session_open' OR v_attempt.payment_intent_id<>''
     OR v_request.state<>'bound' OR v_request.attempt_id<>v_attempt.id
     OR v_attempt.order_id<>v_order.id
     OR v_request.session_id<>v_evidence.session_id
     OR v_attempt.checkout_session_id<>v_evidence.session_id
     OR v_evidence.order_id<>v_order.id OR v_evidence.attempt_id<>v_attempt.id
     OR v_evidence.provider_account_id<>v_attempt.provider_account_id
     OR v_evidence.environment<>v_order.environment
     OR v_evidence.amount_minor<>v_order.amount_minor
     OR v_evidence.currency<>v_order.currency
     OR v_evidence.price_id<>v_order.stripe_price_id_snapshot
     OR v_evidence.product_id<>v_order.stripe_product_id_snapshot
     OR v_evidence.quantity<>1
     OR EXISTS (SELECT 1 FROM public.store_deliveryentitlement
         WHERE order_id=v_order.id)
     OR EXISTS (SELECT 1 FROM public.store_financialverification
         WHERE order_id=v_order.id)
     OR EXISTS (SELECT 1 FROM public.store_checkoutclosureevidence prior
         WHERE prior.order_id=v_order.id AND prior.id<>v_evidence.id
           AND (prior.result='review'
             OR (prior.payment_intent_id<>''
                 AND prior.payment_intent_id<>v_evidence.payment_intent_id)))
     OR EXISTS (SELECT 1 FROM public.store_financialinvestigation
         WHERE order_id=v_order.id AND kind='hold' AND hold_active)
     OR EXISTS (SELECT 1 FROM public.store_paymentproviderevent e
         WHERE e.provider_account_id=v_attempt.provider_account_id
           AND e.environment=v_order.environment
           AND (e.external_object_id=v_evidence.session_id
             OR e.claimed_operation_id=v_attempt.operation_id
             OR e.claimed_order_public_id=v_order.public_id)
           AND (e.state='contradiction' OR e.event_type IN
             ('checkout.session.completed','checkout.session.async_payment_succeeded',
              'payment_intent.succeeded','charge.succeeded')))
     OR EXISTS (SELECT 1 FROM public.store_checkoutrequest r
         JOIN public.store_paymentattempt a ON a.id=r.attempt_id
         WHERE a.order_id=v_order.id AND r.id<>v_request.id)
     OR EXISTS (SELECT 1 FROM public.store_paymentattempt a
         WHERE a.order_id=v_order.id AND a.id<>v_attempt.id) THEN
    RAISE EXCEPTION 'BL-02B: closure requires complete unpaid evidence';
  END IF;
  v_now := now();
  UPDATE public.store_paymentattempt SET state='expired',
    payment_intent_id=v_evidence.payment_intent_id,
    result_code='provider_expired_unpaid',completed_at=v_now,updated_at=v_now
    WHERE id=v_attempt.id;
  UPDATE public.store_order SET state='closed_unpaid',closed_at=v_now,
    closed_reason='provider_expired_unpaid',updated_at=v_now WHERE id=v_order.id;
  UPDATE public.store_checkoutclosureevidence SET result='closed',closed_at=v_now
    WHERE id=v_evidence.id;
  INSERT INTO public.store_orderauditevent
    (order_id,attempt_id,operation_id,subject,actor,actor_ref,action,
     from_state,to_state,reason,correlation_id,occurred_at)
  VALUES (v_order.id,v_attempt.id,gen_random_uuid(),'order','system','finance_test',
     'provider_unpaid_closure','awaiting_payment','closed_unpaid',
     v_evidence.pi_presence,v_evidence.source_key,v_now);
  RETURN true;
END $$;

CREATE OR REPLACE FUNCTION public.store_bl02b_late_payment(
  p_key uuid,p_order bigint,p_attempt bigint,p_event bigint,p_session text,
  p_intent text,p_account text,p_environment text,p_amount bigint,
  p_currency text,p_price text,p_product text,p_digest text,p_reason text
) RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER
SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order public.store_order%ROWTYPE;
        v_attempt public.store_paymentattempt%ROWTYPE;
        v_event public.store_paymentproviderevent%ROWTYPE;
        v_case bigint;
BEGIN
  IF NOT pg_has_role(session_user,'mp_b03d_executor_test','member')
     OR p_environment<>'test' OR p_digest !~ '^[0-9a-f]{64}$'
     OR p_reason NOT IN ('paid_after_unpaid_closure',
                         'partial_payment_after_unpaid_closure',
                         'contradictory_payment_after_unpaid_closure') THEN
    RAISE EXCEPTION 'BL-02B: unauthorized late-payment investigation';
  END IF;
  SELECT * INTO v_order FROM public.store_order WHERE id=p_order FOR UPDATE;
  SELECT * INTO v_attempt FROM public.store_paymentattempt WHERE id=p_attempt FOR UPDATE;
  IF p_event IS NOT NULL THEN
    SELECT * INTO v_event FROM public.store_paymentproviderevent WHERE id=p_event FOR UPDATE;
  END IF;
  IF v_order.id IS NULL OR v_attempt.id IS NULL
     OR v_order.state<>'closed_unpaid' OR v_order.paid_at IS NOT NULL
     OR v_attempt.order_id<>v_order.id OR v_attempt.state<>'expired'
     OR v_attempt.checkout_session_id<>p_session
     OR v_attempt.provider_account_id<>p_account
     OR v_order.environment<>p_environment OR v_attempt.environment<>p_environment
     OR (p_event IS NOT NULL AND (v_event.id IS NULL
         OR v_event.state NOT IN ('pending_reconciliation','contradiction')
         OR v_event.order_id<>v_order.id OR v_event.attempt_id<>v_attempt.id
         OR v_event.provider_account_id<>p_account OR v_event.environment<>p_environment
         OR v_event.external_object_id<>p_session
         OR v_event.event_type NOT IN ('checkout.session.completed',
              'checkout.session.async_payment_succeeded')
         OR v_event.claimed_payment_status IS DISTINCT FROM 'paid'
         OR v_event.claimed_payment_intent_id IS DISTINCT FROM p_intent
         OR v_event.claimed_amount_minor IS DISTINCT FROM p_amount
         OR v_event.claimed_currency IS DISTINCT FROM p_currency
         OR (v_event.claimed_operation_id IS NOT NULL
             AND v_event.claimed_operation_id<>v_attempt.operation_id)
         OR (v_event.claimed_order_public_id IS NOT NULL
             AND v_event.claimed_order_public_id<>v_order.public_id)))
     OR v_order.amount_minor<>p_amount OR v_order.currency<>p_currency
     OR v_order.stripe_price_id_snapshot<>p_price
     OR v_order.stripe_product_id_snapshot<>p_product
     OR EXISTS (SELECT 1 FROM public.store_deliveryentitlement
         WHERE order_id=v_order.id) THEN
    RAISE EXCEPTION 'BL-02B: late-payment facts do not correlate';
  END IF;
  SELECT id INTO v_case FROM public.store_financialinvestigation
    WHERE request_key=p_key AND kind='incident';
  IF v_case IS NOT NULL THEN RETURN v_case; END IF;
  INSERT INTO public.store_financialinvestigation
    (request_key,kind,state,order_id,provider_event_id,reason_code,result_code,
     hold_active,requested_at,finished_at,retry_count)
  VALUES (p_key,'incident','review',p_order,p_event,
     p_reason,'priority_financial_review',false,now(),now(),0)
  RETURNING id INTO v_case;
  INSERT INTO public.store_orderauditevent
    (order_id,attempt_id,operation_id,subject,actor,actor_ref,action,
     from_state,to_state,reason,correlation_id,occurred_at)
  VALUES (p_order,p_attempt,gen_random_uuid(),'order','system',
     CASE WHEN p_event IS NULL THEN 'authenticated_requery'
          ELSE 'event:' || p_event::text END,'late_payment_after_closure',
     'closed_unpaid','review',p_digest,NULL,now());
  RETURN v_case;
END $$;
"""


EVENT_LOCK = """
CREATE OR REPLACE FUNCTION public.store_bl02b_event_lock() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE v_order bigint;
BEGIN
  IF TG_OP='INSERT' AND NEW.environment='test' THEN
    SELECT a.order_id INTO v_order FROM public.store_paymentattempt a
    WHERE a.provider_account_id=NEW.provider_account_id
      AND a.environment=NEW.environment
      AND (a.checkout_session_id=NEW.external_object_id
        OR (NEW.claimed_operation_id IS NOT NULL
          AND a.operation_id=NEW.claimed_operation_id))
    ORDER BY a.id LIMIT 1;
    IF v_order IS NOT NULL THEN
      PERFORM 1 FROM public.store_order WHERE id=v_order FOR UPDATE;
    END IF;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER store_bl02b_event_lock_trg BEFORE INSERT
ON public.store_paymentproviderevent FOR EACH ROW
EXECUTE FUNCTION public.store_bl02b_event_lock();
"""


AUTH = "current_user = 'mp_b03d_owner' AND pg_has_role(session_user, 'mp_b03d_executor_test', 'member')"

ORDER_BRANCH = """IF OLD.state = 'awaiting_payment' AND NEW.state = 'closed_unpaid' THEN
            IF NOT (""" + AUTH + """ AND NEW.closed_at IS NOT NULL
              AND NEW.closed_reason='provider_expired_unpaid'
              AND OLD.paid_at IS NULL AND NEW.paid_at IS NULL
              AND EXISTS (SELECT 1 FROM public.store_checkoutclosureevidence e
                WHERE e.order_id=OLD.id AND e.result='observed'
                  AND e.checked_at>=now()-interval '5 minutes'
                  AND EXISTS (SELECT 1 FROM public.store_paymentattempt a
                    WHERE a.id=e.attempt_id AND a.order_id=OLD.id
                      AND a.state='expired'))) THEN
              RAISE EXCEPTION 'BL-02B: unauthorized unpaid closure';
            END IF;
        ELSIF """

ATTEMPT_BRANCH = """IF OLD.state = 'session_open' AND NEW.state = 'expired' THEN
            IF NOT (""" + AUTH + """ AND NEW.completed_at IS NOT NULL
              AND NEW.result_code='provider_expired_unpaid'
              AND NEW.checkout_session_id=OLD.checkout_session_id
              AND NEW.payment_intent_id IN ('',
                (SELECT e.payment_intent_id FROM public.store_checkoutclosureevidence e
                 WHERE e.attempt_id=OLD.id AND e.result='observed'
                 ORDER BY e.checked_at DESC LIMIT 1))
              AND EXISTS (SELECT 1 FROM public.store_checkoutclosureevidence e
                WHERE e.attempt_id=OLD.id AND e.order_id=OLD.order_id
                  AND e.session_id=OLD.checkout_session_id
                  AND e.payment_intent_id=NEW.payment_intent_id
                  AND e.result='observed'
                  AND e.checked_at>=now()-interval '5 minutes')) THEN
              RAISE EXCEPTION 'BL-02B: unauthorized expired attempt';
            END IF;
        ELSIF """


def _function(cursor, signature):
    cursor.execute('SELECT pg_get_functiondef(%s::regprocedure)', (signature,))
    return cursor.fetchone()[0]


def _replace_once(source, old, new):
    if source.count(old) != 1:
        raise RuntimeError('BL-02B: unexpected restricted function layout')
    return source.replace(old, new, 1)


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('REVOKE ALL ON public.store_checkoutclosureevidence FROM PUBLIC')
        cursor.execute('REVOKE ALL ON SEQUENCE public.store_checkoutclosureevidence_id_seq FROM PUBLIC')
        cursor.execute('GRANT SELECT,INSERT,UPDATE ON public.store_checkoutclosureevidence TO mp_b03d_owner')
        cursor.execute('GRANT USAGE,SELECT ON SEQUENCE public.store_checkoutclosureevidence_id_seq TO mp_b03d_owner')
        cursor.execute('GRANT SELECT ON public.store_checkoutclosureevidence TO mpint02_web')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_record(uuid,bigint,bigint,bigint,text,text,text,text,text,text,text,text,bigint,bigint,bigint,text,boolean,integer,text,bigint,text,text,text,integer,text,text)')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_late_payment(bigint,bigint,bigint,text,text,text,text,bigint,text,text,text,text)')
        cursor.execute(EVIDENCE_GUARD)
        cursor.execute(RECORD_AND_CLOSE)
        cursor.execute(EVENT_LOCK)
        for signature in (
            'public.store_bl02b_evidence_guard()',
            'public.store_bl02b_record(uuid,bigint,bigint,bigint,text,text,text,text,text,text,text,text,bigint,bigint,bigint,text,boolean,integer,text,bigint,text,text,text,integer,text,text,timestamptz)',
            'public.store_bl02b_close(bigint)',
            'public.store_bl02b_late_payment(uuid,bigint,bigint,bigint,text,text,text,text,bigint,text,text,text,text,text)',
            'public.store_bl02b_event_lock()',
        ):
            cursor.execute(f'ALTER FUNCTION {signature} OWNER TO mp_b03d_owner')
            cursor.execute(f'REVOKE ALL ON FUNCTION {signature} FROM PUBLIC')
            if signature not in ('public.store_bl02b_evidence_guard()',
                                 'public.store_bl02b_event_lock()'):
                cursor.execute(f'GRANT EXECUTE ON FUNCTION {signature} TO mp_b03d_executor_test')
        order = _function(cursor, 'public.store_r01_order_guard()')
        cursor.execute(_replace_once(order,
            "IF OLD.state = 'created' AND NEW.state = 'awaiting_payment' THEN",
            ORDER_BRANCH + "OLD.state = 'created' AND NEW.state = 'awaiting_payment' THEN"))
        attempt = _function(cursor, 'public.store_r01_attempt_guard()')
        cursor.execute(_replace_once(attempt,
            "IF OLD.state = 'prepared' AND NEW.state = 'session_open' THEN",
            ATTEMPT_BRANCH + "OLD.state = 'prepared' AND NEW.state = 'session_open' THEN"))


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('SELECT EXISTS(SELECT 1 FROM public.store_checkoutclosureevidence)')
        if cursor.fetchone()[0]:
            raise RuntimeError('BL-02B: negative evidence exists; review rollback')
        order = _function(cursor, 'public.store_r01_order_guard()')
        cursor.execute(_replace_once(order, ORDER_BRANCH,
            'IF '))
        attempt = _function(cursor, 'public.store_r01_attempt_guard()')
        cursor.execute(_replace_once(attempt, ATTEMPT_BRANCH,
            'IF '))
        cursor.execute('DROP FUNCTION public.store_bl02b_close(bigint)')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_late_payment(uuid,bigint,bigint,bigint,text,text,text,text,bigint,text,text,text,text,text)')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_late_payment(bigint,bigint,bigint,text,text,text,text,bigint,text,text,text,text)')
        cursor.execute('DROP TRIGGER IF EXISTS store_bl02b_event_lock_trg ON public.store_paymentproviderevent')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_event_lock()')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_record(uuid,bigint,bigint,bigint,text,text,text,text,text,text,text,text,bigint,bigint,bigint,text,boolean,integer,text,bigint,text,text,text,integer,text,text,timestamptz)')
        cursor.execute('DROP FUNCTION IF EXISTS public.store_bl02b_record(uuid,bigint,bigint,bigint,text,text,text,text,text,text,text,text,bigint,bigint,bigint,text,boolean,integer,text,bigint,text,text,text,integer,text)')
        cursor.execute('DROP TRIGGER store_bl02b_evidence_guard_trg ON public.store_checkoutclosureevidence')
        cursor.execute('DROP FUNCTION public.store_bl02b_evidence_guard()')
