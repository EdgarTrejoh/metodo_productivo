"""Criterios compartidos de incidencias de pago posteriores a un cierre impago."""

from django.db.models import Q

LATE_PAYMENT_CONFIRMED = 'paid_after_unpaid_closure'
LATE_PAYMENT_PARTIAL = 'partial_payment_after_unpaid_closure'
LATE_PAYMENT_CONTRADICTORY = 'contradictory_payment_after_unpaid_closure'

BLOCKING_LATE_PAYMENT_REASONS = (
    LATE_PAYMENT_CONFIRMED,
    LATE_PAYMENT_PARTIAL,
    LATE_PAYMENT_CONTRADICTORY,
)


def has_blocking_late_payment(order):
    from store.models import FinancialInvestigation

    return FinancialInvestigation.objects.filter(
        order=order,
        kind=FinancialInvestigation.Kind.INCIDENT,
        reason_code__in=BLOCKING_LATE_PAYMENT_REASONS,
        state__in=(FinancialInvestigation.State.REQUESTED,
                   FinancialInvestigation.State.CLAIMED,
                   FinancialInvestigation.State.PENDING,
                   FinancialInvestigation.State.REVIEW),
    ).exists()


def closed_checkout_is_safe(order):
    """La evidencia conocida permite continuar una intención cerrada sin pago."""
    from store.models import (CheckoutClosureEvidence, CheckoutRequest,
        FinancialInvestigation, FinancialVerification, Order, PaymentAttempt,
        PaymentProviderEvent)

    if order.state != Order.State.CLOSED_UNPAID:
        return False
    if (FinancialVerification.objects.filter(order=order).filter(
            Q(paid_at__isnull=False) | Q(state=FinancialVerification.State.REVIEW)).exists()
            or PaymentAttempt.objects.filter(order=order,
                state__in=PaymentAttempt.ACTIVE_STATES).exists()
            or CheckoutRequest.objects.filter(attempt__order=order,
                state=CheckoutRequest.State.UNCERTAIN).exists()
            or CheckoutClosureEvidence.objects.filter(order=order, result='review').exists()
            or FinancialInvestigation.objects.filter(order=order,
                kind=FinancialInvestigation.Kind.HOLD, hold_active=True).exists()
            or FinancialInvestigation.objects.filter(order=order,
                kind=FinancialInvestigation.Kind.INCIDENT,
                state__in=(FinancialInvestigation.State.REQUESTED,
                           FinancialInvestigation.State.CLAIMED,
                           FinancialInvestigation.State.PENDING,
                           FinancialInvestigation.State.REVIEW)).exists()
            or has_blocking_late_payment(order)):
        return False
    return not PaymentProviderEvent.objects.filter(order=order).filter(
        Q(claimed_payment_status='paid') |
        Q(event_type__in=('checkout.session.completed',
            'checkout.session.async_payment_succeeded',
            'payment_intent.succeeded', 'charge.succeeded')) |
        Q(state=PaymentProviderEvent.State.CONTRADICTION)).exists()


def checkout_lineage_is_safe(order, *, include_self=False, lock=False):
    """Comprueba toda la cadena de reinicios; rechaza enlaces ambiguos o cíclicos."""
    from store.models import Order, OrderAuditEvent

    seen = set()
    current = order
    first = True
    while True:
        if current.pk in seen:
            return False
        seen.add(current.pk)
        if lock:
            current = Order.objects.select_for_update().get(pk=current.pk)
        if (include_self or not first) and not closed_checkout_is_safe(current):
            return False
        links = list(OrderAuditEvent.objects.filter(order=current,
            action='checkout_restarted_from_closed').values_list(
                'correlation_id', flat=True)[:2])
        if not links:
            return True
        if len(links) != 1 or links[0] is None:
            return False
        parent = Order.objects.filter(public_id=links[0]).first()
        if (parent is None or parent.product_id != current.product_id
                or parent.environment != current.environment):
            return False
        current = parent
        first = False
