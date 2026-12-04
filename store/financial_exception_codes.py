"""Sanitized operational categories; financial authority remains in SQL B-03D."""

TEMPORARY = frozenset({
    'provider_unavailable', 'charge_unavailable', 'charge_incomplete',
    'capture_evidence_incomplete', 'missing_success_event',
    'file_temporarily_unavailable', 'await_session_binding',
    'provider_requery_required', 'payment_pending',
})
REVIEWABLE = frozenset({
    'provider_object_missing', 'provider_response_invalid',
    'capture_or_received_mismatch', 'capture_method_mismatch',
    'amount_received_mismatch', 'payment_status_mismatch',
    'webhook_evidence_mismatch', 'unresolved_contradiction',
})
FINANCIAL_CONFLICT = frozenset({
    'provider_account_or_environment', 'provider_purchase_mismatch',
    'multiple_success_events', 'success_event_mismatch',
    'charge_correlation_mismatch', 'charge_terms_mismatch',
    'charge_refunded_or_disputed', 'amount_capturable_mismatch',
    'charge_not_captured', 'charge_amount_mismatch',
    'capture_evidence_changed', 'payment_intent_mismatch',
})
IDENTITY_OR_FILE = frozenset({
    'identity_absent', 'identity_invalid', 'identity_conflict',
    'identity_mismatch', 'file_identity_missing', 'file_identity_mismatch',
})


def classify_exception(reason, *, after_grant=False):
    if reason in ('paid_after_unpaid_closure', 'priority_financial_review'):
        return 'Prioridad: pago observado tras cierre impago'
    if after_grant:
        return 'Incidencia posterior a la concesión'
    if reason in TEMPORARY:
        return 'Evidencia temporalmente indisponible'
    if reason in REVIEWABLE:
        return 'Revisión potencialmente subsanable'
    if reason in FINANCIAL_CONFLICT:
        return 'Contradicción financiera'
    if reason in IDENTITY_OR_FILE:
        return 'Identidad o archivo'
    if reason == 'unknown_session':
        return 'Evento sin correlación exacta'
    return 'Excepción pendiente de clasificación'
