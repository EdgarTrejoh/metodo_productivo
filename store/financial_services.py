"""Conciliación B-03D local con proveedor simulado y rol SQL separado."""

import hashlib
import json
import uuid
import re
import psycopg
from dataclasses import dataclass
from datetime import timedelta, timezone as dt_timezone

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, models
from django.utils import timezone

from store.file_versions import (FileVersionMismatch, FileVersionTransientError,
                                 FileVersionUnavailable, verify_file_version)
from store.financial_provider import (ProviderEvidenceIncomplete, ProviderUnavailable,
                                      SimulatedFinancialProvider)
from store.models import (CheckoutRequest, DeliveryEntitlement, FinancialVerification, Order,
                          PaymentAttempt, PaymentProviderEvent, ProductFileVersion)


class FinancialConflict(ValueError):
    pass


@dataclass(frozen=True)
class ReconciliationResult:
    state: str
    verification_id: int | None = None
    entitlement_id: int | None = None
    reason: str = ''


def _same_datetime(value):
    return value is not None and timezone.is_aware(value)


def _identity_value(email):
    if email is None or email == '':
        return 'absent', ''
    if not isinstance(email, str):
        return 'invalid', ''
    normalized = email.strip().lower()
    if not normalized:
        return 'absent', ''
    if (len(normalized) > 254 or '..' in normalized
            or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z0-9-]{2,63}", normalized)):
        return 'invalid', ''
    local, domain = normalized.split('@')
    if (local.startswith('.') or local.endswith('.')
            or any(not label or label.startswith('-') or label.endswith('-')
                   for label in domain.split('.'))):
        return 'invalid', ''
    try:
        validate_email(normalized)
    except ValidationError:
        return 'invalid', ''
    return 'valid', normalized


def _record_identity_with_key(finance_connection, verification_id, email, *, source=''):
    result, normalized = _identity_value(email)
    material = f'bl01-identity|{verification_id}|{result}|{normalized}'
    key = uuid.uuid5(uuid.NAMESPACE_URL, material + (f'|{source}' if source else ''))
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute('SELECT public.store_bl01_record_identity(%s::bigint,%s::uuid,%s,%s)',
                           (verification_id, str(key), result, normalized))
            cursor.execute('SELECT public.store_bl01_identity_result(%s::uuid)', (str(key),))
            evaluated = cursor.fetchone()[0]
        finance_connection.commit()
    except Exception:
        finance_connection.rollback()
        raise
    return evaluated, key


def _record_identity(finance_connection, verification_id, email):
    return _record_identity_with_key(finance_connection, verification_id, email)[0]


def _record_postgrant_incident(finance_connection, verification, reason,
                               *, provider_event_id=None, observation=''):
    """Conserva un código saneado; nunca modifica la concesión histórica."""
    key = uuid.uuid5(uuid.NAMESPACE_URL,
        f'bl02-postgrant|{verification.pk}|{provider_event_id or "periodic"}|'
        f'{reason}|{observation}')
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_record_incident('
                           '%s::bigint,%s::bigint,%s::bigint,%s::uuid,%s)',
                           (verification.order_id, verification.pk, provider_event_id,
                            str(key), reason))
        finance_connection.commit()
    except Exception:
        finance_connection.rollback()
        raise


def _requery_digest(session, intent, line, event, charge):
    """Audit digest of authenticated financial facts, without buyer identity."""
    facts = (
        session.id, session.account_id, session.environment, session.status,
        session.payment_status, session.payment_intent_id, session.amount_total,
        session.currency, intent.id, intent.status, intent.capture_method,
        intent.amount, intent.amount_received, intent.amount_capturable,
        intent.latest_charge_id, line.price_id, line.product_id, line.quantity,
        line.amount_total, line.currency, event.id, event.type, event.object_id,
        event.account_id, event.environment, event.created.isoformat(),
        None if charge is None else (
            charge.id, charge.payment_intent_id, charge.account_id,
            charge.environment, charge.captured, charge.amount,
            charge.amount_captured, charge.currency, charge.amount_refunded,
            charge.disputed),
    )
    return hashlib.sha256(json.dumps(facts, separators=(',', ':'),
                                     ensure_ascii=True).encode('ascii')).hexdigest()


def _provider_facts(order, attempt, request, provider):
    if provider.account_id != attempt.provider_account_id or provider.environment != 'test':
        raise FinancialConflict('provider_account_or_environment')
    session = provider.get_session(request.session_id)
    intent = provider.get_intent(session.payment_intent_id)
    lines = provider.get_all_lines(session.id)
    if (session.id != request.session_id or session.id != attempt.checkout_session_id
            or session.account_id != attempt.provider_account_id
            or session.environment != order.environment
            or session.client_reference_id != str(order.public_id)
            or session.mode != 'payment'
            or session.amount_total != order.amount_minor
            or session.currency.upper() != 'MXN'
            or session.amount_discount != 0 or session.amount_tax != 0
            or session.amount_shipping != 0
            or intent.id != session.payment_intent_id
            or intent.account_id != session.account_id
            or intent.environment != session.environment
            or intent.amount != order.amount_minor
            or intent.currency.upper() != 'MXN'
            or len(lines) != 1 or lines[0].quantity != 1
            or lines[0].price_id != order.stripe_price_id_snapshot
            or lines[0].product_id != order.stripe_product_id_snapshot
            or lines[0].amount_total != order.amount_minor
            or lines[0].currency.upper() != 'MXN'):
        raise FinancialConflict('provider_purchase_mismatch')
    if (session.payment_status == 'paid') != (intent.status == 'succeeded'):
        raise FinancialConflict('payment_status_mismatch')
    if session.status == 'open' and session.payment_status != 'paid':
        return session, intent, lines[0], None, 'payment_pending', None
    if session.status != 'complete':
        raise FinancialConflict('provider_purchase_mismatch')
    if session.payment_status != 'paid' or intent.status != 'succeeded':
        return session, intent, lines[0], None, 'payment_pending', None
    if intent.capture_method not in ('automatic', 'automatic_async'):
        raise FinancialConflict('capture_method_mismatch')
    if intent.amount_received != order.amount_minor:
        raise FinancialConflict('amount_received_mismatch')
    events = provider.find_success_events(intent.id)
    if len(events) > 1:
        raise FinancialConflict('multiple_success_events')
    if not events:
        return session, intent, lines[0], None, 'missing_success_event', None
    event = events[0]
    if (not event.id or event.type != 'payment_intent.succeeded'
            or event.object_id != intent.id
            or event.account_id != attempt.provider_account_id
            or event.environment != order.environment
            or not _same_datetime(event.created)
            or event.created.microsecond != 0
            or not _same_datetime(session.created)
            or not _same_datetime(intent.created)
            or event.created < session.created
            or event.created < intent.created
            or event.created > timezone.now() + timedelta(minutes=5)):
        raise FinancialConflict('success_event_mismatch')
    if intent.capture_method == 'automatic':
        return session, intent, lines[0], event, '', None
    if type(intent.amount_capturable) is not int or intent.amount_capturable < 0:
        return session, intent, lines[0], event, 'capture_evidence_incomplete', None
    if not intent.latest_charge_id:
        return session, intent, lines[0], event, 'charge_unavailable', None
    try:
        charge = provider.get_charge(intent.latest_charge_id)
    except ProviderEvidenceIncomplete:
        return session, intent, lines[0], event, 'charge_incomplete', None
    except (ProviderUnavailable, KeyError):
        return session, intent, lines[0], event, 'charge_unavailable', None
    if (charge.id != intent.latest_charge_id or charge.payment_intent_id != intent.id
            or charge.account_id != intent.account_id
            or charge.environment != intent.environment):
        issue = 'charge_correlation_mismatch'
    elif charge.currency.upper() != order.currency or charge.amount != order.amount_minor:
        issue = 'charge_terms_mismatch'
    elif charge.amount_refunded != 0 or charge.disputed:
        issue = 'charge_refunded_or_disputed'
    elif intent.amount_capturable != 0:
        issue = 'amount_capturable_mismatch'
    elif not charge.captured:
        issue = 'charge_not_captured'
    elif charge.amount_captured != order.amount_minor:
        issue = 'charge_amount_mismatch'
    else:
        issue = ''
    return session, intent, lines[0], event, issue, charge


def _file_status(order):
    version = ProductFileVersion.objects.filter(product_id=order.product_id,
        object_identifier=order.file_key_snapshot,
        version_id=order.file_revision_snapshot,
        sha256=order.file_sha256_snapshot,
        size_bytes=order.file_size_bytes_snapshot).first()
    if version is None:
        return 'review', 'file_identity_missing'
    try:
        verify_file_version(version)
    except (FileVersionUnavailable, FileVersionTransientError):
        return 'pending_delivery', 'file_temporarily_unavailable'
    except FileVersionMismatch:
        return 'review', 'file_identity_mismatch'
    return 'ready', ''


def _record_review(order, attempt, request, finance_connection, reason):
    """Conserva una contradicción saneada sin afirmar que el proveedor pagó."""
    source_key = uuid.uuid5(uuid.NAMESPACE_URL,
        f'b03d-review|{attempt.provider_account_id}|{order.environment}|'
        f'{request.session_id}|{attempt.operation_id}|{reason}')
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute("""SELECT public.store_b03d_record(
                %s::uuid,%s::bigint,%s::bigint,NULL::bigint,%s,%s,%s,%s,%s,
                NULL::timestamptz,%s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
                (str(source_key), order.pk, attempt.pk, attempt.provider_account_id,
                 order.environment, request.session_id, 'unverified', '',
                 order.amount_minor, order.currency, order.stripe_price_id_snapshot,
                 order.stripe_product_id_snapshot, 1, 'review', reason))
            verification_id = cursor.fetchone()[0]
        finance_connection.commit()
    except Exception:
        finance_connection.rollback()
        raise
    return ReconciliationResult('review', verification_id, reason=reason)


def _record_identity_review(order, attempt, request, finance_connection,
                            session, intent, line, success_event, reason):
    paid_at = success_event.created.astimezone(dt_timezone.utc)
    key = uuid.uuid5(uuid.NAMESPACE_URL,
        f'bl01-review|{attempt.provider_account_id}|{session.id}|{intent.id}|'
        f'{success_event.id}|{reason}')
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute("""SELECT public.store_b03d_record(
                %s::uuid,%s::bigint,%s::bigint,%s::bigint,%s,%s,%s,%s,%s,%s::timestamptz,
                %s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
                (str(key), order.pk, attempt.pk, None,
                 attempt.provider_account_id, order.environment, session.id, intent.id,
                 success_event.id, paid_at, order.amount_minor, order.currency,
                 line.price_id, line.product_id, line.quantity, 'review', reason))
            verification_id = cursor.fetchone()[0]
        finance_connection.commit()
    except Exception:
        finance_connection.rollback()
        raise
    return ReconciliationResult('review', verification_id, reason=reason)


def _same_ready_facts(verification, order, attempt, session, intent, success_event, charge=None):
    return (verification.order_id == order.pk and verification.attempt_id == attempt.pk
        and verification.provider_account_id == attempt.provider_account_id
        and verification.environment == order.environment
        and verification.session_id == session.id
        and verification.payment_intent_id == intent.id
        and verification.success_event_id == success_event.id
        and verification.paid_at == success_event.created.astimezone(dt_timezone.utc)
        and verification.amount_minor == order.amount_minor
        and verification.currency == order.currency
        and verification.price_id == order.stripe_price_id_snapshot
        and verification.product_id == order.stripe_product_id_snapshot
        and verification.quantity == 1
        and ((intent.capture_method == 'automatic'
              and verification.capture_method is None) or (
            charge is not None and verification.capture_method == 'automatic_async'
            and verification.session_status == session.status
            and verification.session_payment_status == session.payment_status
            and verification.intent_status == intent.status
            and verification.intent_amount_received == intent.amount_received
            and verification.amount_capturable == intent.amount_capturable
            and verification.charge_id == charge.id
            and verification.charge_payment_intent_id == charge.payment_intent_id
            and verification.charge_account_id == charge.account_id
            and verification.charge_environment == charge.environment
            and verification.charge_captured == charge.captured
            and verification.charge_amount_minor == charge.amount
            and verification.charge_amount_captured == charge.amount_captured
            and verification.charge_currency == charge.currency.upper()
            and verification.charge_amount_refunded == charge.amount_refunded
            and verification.charge_disputed == charge.disputed)))


def _record_async_verification(cursor, *, key, order, attempt, event_row,
                               session, intent, line, success_event, charge,
                               state, reason):
    cursor.execute("""SELECT public.store_b03d_record_async(
        %s::uuid,%s::bigint,%s::bigint,%s::bigint,%s,%s,%s,%s,%s,%s::timestamptz,
        %s::bigint,%s,%s,%s,%s::integer,%s,%s,
        %s,%s,%s,%s::bigint,%s::bigint,%s,%s,%s,%s,%s::boolean,
        %s::bigint,%s::bigint,%s,%s::bigint,%s::boolean)""",
        (str(key), order.pk, attempt.pk, event_row.pk if event_row else None,
         attempt.provider_account_id, order.environment, session.id, intent.id,
         success_event.id, success_event.created.astimezone(dt_timezone.utc),
         order.amount_minor, order.currency, line.price_id, line.product_id,
         line.quantity, state, reason, session.status, session.payment_status,
         intent.status, intent.amount_received, intent.amount_capturable,
         charge.id, charge.payment_intent_id, charge.account_id,
         charge.environment, charge.captured, charge.amount,
         charge.amount_captured, charge.currency.upper(),
         charge.amount_refunded, charge.disputed))
    return cursor.fetchone()[0]


def reconcile_simulated_payment(*, order_id, provider, finance_connection, provider_event_id=None):
    if type(provider) is not SimulatedFinancialProvider:
        raise FinancialConflict('simulator_required')
    return _reconcile_payment(order_id=order_id, provider=provider,
        finance_connection=finance_connection, provider_event_id=provider_event_id)


def reconcile_test_payment(*, order_id, provider, finance_connection, provider_event_id=None):
    """Conciliación TEST explícita, sin autoridad financiera en el proceso web."""
    from store.stripe_test_provider import StripeTestProvider
    if type(provider) is not StripeTestProvider or not settings.STRIPE_TEST_ADAPTER_ENABLED:
        raise FinancialConflict('stripe_test_provider_disabled')
    return _reconcile_payment(order_id=order_id, provider=provider,
        finance_connection=finance_connection, provider_event_id=provider_event_id)


def investigate_test_payment(*, order_id, provider, finance_connection,
                             provider_event_id=None):
    """Reconsulta y conserva evidencia, sin invocar la concesión B-03D."""
    from store.stripe_test_provider import StripeTestProvider
    if type(provider) is not StripeTestProvider or not settings.STRIPE_TEST_ADAPTER_ENABLED:
        raise FinancialConflict('stripe_test_provider_disabled')
    return _reconcile_payment(order_id=order_id, provider=provider,
        finance_connection=finance_connection, provider_event_id=provider_event_id,
        allow_confirmation=False)


def _reconcile_payment(*, order_id, provider, finance_connection, provider_event_id=None,
                       allow_confirmation=True):
    """Consulta sin bloqueo de BD; la función SQL revalida y concede atómicamente.

    finance_connection es una conexión psycopg autenticada con un login distinto
    del usuario web y miembro solo de mp_b03d_executor_test.
    """
    if connection.vendor != 'postgresql':
        raise FinancialConflict('postgresql_required')
    order = Order.objects.get(pk=order_id)
    if order.state == Order.State.CLOSED_UNPAID:
        from store.checkout_closure import investigate_late_test_payment
        result = investigate_late_test_payment(order_id=order_id,
            event_id=provider_event_id, provider=provider,
            finance_connection=finance_connection)
        return ReconciliationResult(result.state, reason=result.reason)
    if order.state == Order.State.PAID:
        entitlement = DeliveryEntitlement.objects.get(order=order)
        verification = FinancialVerification.objects.get(order=order, state='applied')
        postgrant_issue = ''
        checked_facts = False
        if (verification.capture_method == 'automatic_async' or provider_event_id is not None
                or not allow_confirmation):
            attempt = PaymentAttempt.objects.get(pk=verification.attempt_id)
            request = CheckoutRequest.objects.get(attempt=attempt)
            checked_charge = None
            checked_event = None
            try:
                checked_session, checked_intent, checked_line, checked_event, issue, checked_charge = (
                    _provider_facts(order, attempt, request, provider))
                checked_facts = True
            except ProviderUnavailable:
                postgrant_issue = 'provider_unavailable'
            except FinancialConflict as exc:
                postgrant_issue = str(exc)
            except KeyError:
                postgrant_issue = 'provider_object_missing'
            except ValueError:
                postgrant_issue = 'provider_response_invalid'
            if checked_facts and checked_event is not None and (
                    verification.capture_method != 'automatic_async' or checked_charge is not None):
                postgrant_issue = issue or (
                    '' if _same_ready_facts(verification, order, attempt, checked_session,
                                            checked_intent, checked_event, checked_charge)
                    else 'capture_evidence_changed')
                if postgrant_issue and checked_charge is not None:
                    key = uuid.uuid5(uuid.NAMESPACE_URL,
                        f'b03d-postgrant|{verification.pk}|{checked_charge.id}|'
                        f'{checked_charge.payment_intent_id}|{checked_charge.account_id}|'
                        f'{checked_charge.environment}|{checked_charge.captured}|'
                        f'{checked_charge.amount}|{checked_charge.amount_captured}|'
                        f'{checked_charge.currency}|{checked_charge.amount_refunded}|'
                        f'{checked_charge.disputed}|{postgrant_issue}')
                    try:
                        with finance_connection.cursor() as cursor:
                            _record_async_verification(cursor, key=key, order=order,
                                attempt=attempt, event_row=None, session=checked_session,
                                intent=checked_intent, line=checked_line,
                                success_event=checked_event, charge=checked_charge,
                                state='review', reason=postgrant_issue)
                        finance_connection.commit()
                    except Exception:
                        finance_connection.rollback()
                        raise
            elif checked_facts:
                postgrant_issue = issue or 'postgrant_evidence_incomplete'
            if postgrant_issue:
                observation = (f'{checked_charge.id}|{checked_charge.amount_captured}|'
                               f'{checked_charge.amount_refunded}|{checked_charge.disputed}'
                               if checked_charge else '')
                _record_postgrant_incident(finance_connection, verification, postgrant_issue,
                    provider_event_id=provider_event_id, observation=observation)
        # Una observación posterior se conserva, sin revocar una concesión aplicada.
        try:
            session = provider.get_session(verification.session_id)
        except ProviderUnavailable:
            session = None
        if session is not None:
            if (session.id != verification.session_id
                    or session.account_id != verification.provider_account_id
                    or session.environment != verification.environment
                    or session.payment_intent_id != verification.payment_intent_id
                    or session.client_reference_id != str(order.public_id)):
                raise FinancialConflict('provider_purchase_mismatch')
            identity_result, identity_key = _record_identity_with_key(
                finance_connection, verification.pk, session.customer_email,
                source=f'late-event-{provider_event_id}' if provider_event_id else '')
        else:
            identity_result = ''
            identity_key = None
        with finance_connection.cursor() as cursor:
            cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)', (verification.pk,))
            if cursor.fetchone()[0] != entitlement.pk:
                raise FinancialConflict('applied_entitlement_mismatch')
        finance_connection.commit()
        if (provider_event_id is not None and not postgrant_issue and checked_facts
                and identity_result == 'valid'):
            try:
                with finance_connection.cursor() as cursor:
                    cursor.execute('SELECT public.store_bl02_record_requery('
                                   '%s::bigint,%s::bigint,%s::uuid,%s)',
                                   (provider_event_id, verification.pk, str(identity_key),
                                    _requery_digest(checked_session, checked_intent,
                                        checked_line, checked_event, checked_charge)))
                    requery_id = cursor.fetchone()[0]
                    cursor.execute('SELECT public.store_bl02_corrob_event('
                                   '%s::bigint,%s::bigint,%s::uuid,%s::bigint)',
                                   (provider_event_id, verification.pk, str(identity_key),
                                    requery_id))
                    cursor.fetchone()
                finance_connection.commit()
            except Exception:
                finance_connection.rollback()
                raise
        return ReconciliationResult('applied', verification.pk, entitlement.pk,
                                    'identity_conflict' if identity_result == 'conflict'
                                    else postgrant_issue)
    attempt = PaymentAttempt.objects.get(order=order, state=PaymentAttempt.State.SESSION_OPEN)
    request = CheckoutRequest.objects.get(attempt=attempt, state=CheckoutRequest.State.BOUND)
    if order.environment != 'test' or order.state != Order.State.AWAITING_PAYMENT:
        raise FinancialConflict('order_not_open_in_test')
    if PaymentProviderEvent.objects.filter(state='contradiction',
            provider_account_id=attempt.provider_account_id, environment=order.environment).filter(
                models.Q(attempt=attempt) | models.Q(external_object_id=attempt.checkout_session_id)
                | models.Q(claimed_operation_id=attempt.operation_id)
                | models.Q(claimed_order_public_id=order.public_id)).exists():
        return _record_review(order, attempt, request, finance_connection,
                              'unresolved_contradiction')
    try:
        session, intent, line, success_event, issue, charge = _provider_facts(order, attempt, request, provider)
    except FinancialConflict as exc:
        return _record_review(order, attempt, request, finance_connection, str(exc))
    except KeyError:
        return _record_review(order, attempt, request, finance_connection,
                              'provider_object_missing')
    except ProviderUnavailable:
        return ReconciliationResult('pending', reason='provider_unavailable')
    except ValueError as exc:
        return _record_review(order, attempt, request, finance_connection,
                              'provider_response_invalid')
    if issue == 'payment_pending':
        return ReconciliationResult('pending', reason=issue)
    event_row = None
    if provider_event_id is not None:
        event_row = PaymentProviderEvent.objects.get(pk=provider_event_id)
        if (event_row.external_object_id != session.id
                or event_row.provider_account_id != attempt.provider_account_id
                or event_row.environment != order.environment
                or event_row.state != PaymentProviderEvent.State.PENDING):
            return _record_review(order, attempt, request, finance_connection,
                                  'webhook_evidence_mismatch')
    paid_at = success_event.created.astimezone(dt_timezone.utc) if success_event else None
    if issue in ('charge_unavailable', 'charge_incomplete', 'capture_evidence_incomplete'):
        state, reason = 'pending_delivery', issue
    else:
        state, reason = ('review', issue) if issue else _file_status(order)
    capture_key = (f'|{session.status}|{session.payment_status}|{intent.status}|'
                   f'{intent.amount_received}|{intent.amount_capturable}|{charge.id}|'
                   f'{charge.payment_intent_id}|{charge.account_id}|{charge.environment}|'
                   f'{charge.captured}|{charge.amount}|{charge.amount_captured}|'
                   f'{charge.currency}|{charge.amount_refunded}|{charge.disputed}'
                   if charge else ('|automatic_async|capture_incomplete'
                                   if intent.capture_method == 'automatic_async' else ''))
    if intent.capture_method == 'automatic_async':
        capture_key += f'|provider_event:{event_row.pk if event_row else "periodic"}'
    source_key = uuid.uuid5(uuid.NAMESPACE_URL,
        f'b03d|{provider.account_id}|test|{session.id}|{intent.id}|'
        f'{success_event.id if success_event else "missing_success_event"}|{state}|{reason}'
        f'{capture_key}')
    previous_ready = (FinancialVerification.objects.filter(order=order, state='ready').first()
                      if state == 'ready' else None)
    if previous_ready and not _same_ready_facts(previous_ready, order, attempt,
                                                 session, intent, success_event, charge):
        return _record_identity_review(order, attempt, request, finance_connection,
            session, intent, line, success_event, 'provider_purchase_mismatch')
    if previous_ready:
        verification_id = previous_ready.pk
    else:
        try:
            with finance_connection.cursor() as cursor:
                if charge is not None:
                    verification_id = _record_async_verification(cursor,
                        key=source_key, order=order, attempt=attempt,
                        event_row=event_row, session=session, intent=intent,
                        line=line, success_event=success_event, charge=charge,
                        state=state, reason=reason)
                else:
                    cursor.execute("""SELECT public.store_b03d_record(
                    %s::uuid,%s::bigint,%s::bigint,%s::bigint,%s,%s,%s,%s,%s,%s::timestamptz,
                    %s::bigint,%s,%s,%s,%s::integer,%s,%s)""",
                    (str(source_key), order.pk, attempt.pk, event_row.pk if event_row else None,
                     provider.account_id, order.environment, session.id, intent.id,
                     success_event.id if success_event else '', paid_at, order.amount_minor,
                     order.currency, line.price_id, line.product_id, line.quantity, state, reason))
                    verification_id = cursor.fetchone()[0]
            finance_connection.commit()
        except psycopg.Error as exc:
            finance_connection.rollback()
            if Order.objects.filter(pk=order.pk,
                    state=Order.State.CLOSED_UNPAID).exists():
                from store.checkout_closure import investigate_late_test_payment
                result = investigate_late_test_payment(order_id=order.pk,
                    event_id=provider_event_id, provider=provider,
                    finance_connection=finance_connection)
                return ReconciliationResult(result.state, reason=result.reason)
            expected_race = (
                isinstance(exc, psycopg.errors.UniqueViolation)
                and exc.diag.constraint_name == 'store_fin_one_ready_order'
            ) or (
                isinstance(exc, psycopg.errors.RaiseException)
                and 'B-03D: verification does not match checkout' in str(exc)
            )
            if not expected_race:
                raise
            applied = FinancialVerification.objects.filter(source_key=source_key, state='applied').first()
            if applied and applied.order_id == order.pk and applied.attempt_id == attempt.pk:
                if not _same_ready_facts(applied, order, attempt, session, intent, success_event, charge):
                    raise FinancialConflict('applied_verification_mismatch')
                observed = _record_identity(finance_connection, applied.pk,
                                            session.customer_email)
                entitlement = DeliveryEntitlement.objects.get(order_id=order.pk,
                    source_attempt_id=attempt.pk, grant_correlation_id=source_key)
                return ReconciliationResult('applied', applied.pk, entitlement.pk,
                    'identity_conflict' if observed == 'conflict' else '')
            concurrent_ready = (FinancialVerification.objects.filter(order=order,
                state='ready').first() if state == 'ready' else None)
            if concurrent_ready and _same_ready_facts(concurrent_ready, order, attempt,
                                                       session, intent, success_event, charge):
                verification_id = concurrent_ready.pk
            else:
                raise
        except Exception:
            finance_connection.rollback()
            raise
    identity_result = _record_identity(finance_connection, verification_id,
                                       session.customer_email)
    identity_reason = {
        'absent': 'identity_absent',
        'invalid': 'identity_invalid',
        'conflict': 'identity_conflict',
    }.get(identity_result, '')
    if not identity_reason and order.buyer_email:
        historical_result, historical_email = _identity_value(order.buyer_email)
        if historical_result != 'valid' or historical_email != _identity_value(session.customer_email)[1]:
            identity_reason = 'identity_mismatch'
    if identity_reason and success_event is not None:
        return _record_identity_review(order, attempt, request, finance_connection,
            session, intent, line, success_event, identity_reason)
    if state == 'review':
        return ReconciliationResult('review', verification_id, reason=reason)
    if reason:
        return ReconciliationResult('pending_delivery', verification_id, reason=reason)
    if not allow_confirmation:
        return ReconciliationResult('ready', verification_id)
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute('SELECT public.store_b03d_confirm(%s::bigint)', (verification_id,))
            entitlement_id = cursor.fetchone()[0]
        finance_connection.commit()
    except psycopg.errors.RaiseException as exc:
        finance_connection.rollback()
        if Order.objects.filter(pk=order.pk,
                state=Order.State.CLOSED_UNPAID).exists():
            from store.checkout_closure import investigate_late_test_payment
            result = investigate_late_test_payment(order_id=order.pk,
                event_id=provider_event_id, provider=provider,
                finance_connection=finance_connection)
            return ReconciliationResult(result.state, reason=result.reason)
        if 'BL-02: financial operation reserved' in str(exc):
            return ReconciliationResult('pending_delivery', verification_id,
                                        reason='financial_operation_reserved')
        if 'B-03D: financial contradiction requires review' in str(exc):
            return ReconciliationResult('review', verification_id,
                                        reason='financial_conflict')
        if 'B-03D: confirmation requires reconciliation' not in str(exc):
            raise
        latest_identity = _record_identity(finance_connection, verification_id,
                                           session.customer_email)
        if latest_identity != 'conflict':
            raise
        applied = FinancialVerification.objects.filter(order=order, state='applied').first()
        if applied:
            entitlement = DeliveryEntitlement.objects.get(order=order)
            return ReconciliationResult('applied', applied.pk, entitlement.pk,
                                        'identity_conflict')
        return _record_identity_review(order, attempt, request, finance_connection,
            session, intent, line, success_event, 'identity_conflict')
    except Exception:
        finance_connection.rollback()
        raise
    return ReconciliationResult('applied', verification_id, entitlement_id)
