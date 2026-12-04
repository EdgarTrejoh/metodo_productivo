"""Criterios compartidos de incidencias de pago posteriores a un cierre impago."""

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
