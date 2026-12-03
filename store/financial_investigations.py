"""Individual TEST investigations; requests never confirm or grant a right."""

from store.financial_provider import ProviderUnavailable
from store.financial_services import FinancialConflict, investigate_test_payment
from store.models import FinancialInvestigation
from store.webhook_evidence import retry_pending_event


def process_investigation(case_id, *, provider, finance_connection,
                          investigate=investigate_test_payment):
    """Claim durably, query outside a transaction, then persist a sanitized result."""
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_claim_investigation(%s::bigint)',
                           (case_id,))
            claim_number = cursor.fetchone()[0]
        finance_connection.commit()
    except Exception:
        finance_connection.rollback()
        raise
    if claim_number is None:
        return False
    case = FinancialInvestigation.objects.select_related('provider_event').get(pk=case_id)
    state = FinancialInvestigation.State.REVIEW
    reason = 'investigation_required'
    verification_id = None
    try:
        order_id = case.order_id
        event_id = case.provider_event_id
        if event_id is not None:
            event = case.provider_event
            session = provider.get_session(event.external_object_id)
            if (session.id != event.external_object_id
                    or session.account_id != event.provider_account_id
                    or session.environment != event.environment):
                reason = 'provider_account_or_environment'
            else:
                classified = retry_pending_event(event_id)
                order_id = order_id or classified.order_id
                if order_id is None:
                    reason = 'unknown_session'
        if order_id is not None and reason not in ('provider_account_or_environment',):
            result = investigate(order_id=order_id, provider=provider,
                finance_connection=finance_connection, provider_event_id=event_id)
            verification_id = result.verification_id
            reason = result.reason or result.state
            state = (FinancialInvestigation.State.PENDING
                     if result.state in ('pending', 'pending_delivery') else
                     FinancialInvestigation.State.REVIEW
                     if result.state == 'review' else FinancialInvestigation.State.COMPLETED)
    except ProviderUnavailable:
        state, reason = FinancialInvestigation.State.PENDING, 'provider_unavailable'
    except FinancialConflict as exc:
        state, reason = FinancialInvestigation.State.REVIEW, str(exc)
    except (KeyError, ValueError):
        state, reason = FinancialInvestigation.State.REVIEW, 'provider_response_invalid'
    try:
        with finance_connection.cursor() as cursor:
            cursor.execute('SELECT public.store_bl02_finish_investigation('
                           '%s::bigint,%s::bigint,%s,%s,%s::bigint)',
                           (case_id, claim_number, state, reason, verification_id))
        finance_connection.commit()
    except Exception:
        finance_connection.rollback()
        raise
    return True
