"""Presentación administrativa de importes y ambiente, sin cambiar hechos."""

from decimal import Decimal


_DECIMALS = {'MXN': 2, 'JPY': 0, 'KWD': 3}


def monetary_amount(minor, currency):
    if minor is None:
        return 'Sin evidencia'
    code = (currency or '').upper()
    decimals = _DECIMALS.get(code)
    if decimals is None:
        return f'{minor:,} unidades menores {code or "(moneda sin evidencia)"}; precisión no configurada'
    amount = Decimal(minor) / (Decimal(10) ** decimals)
    return f'${amount:,.{decimals}f} {code}'


def recorded_environment(value):
    return {'test': 'TEST', 'live': 'LIVE'}.get(value, 'Sin evidencia')
