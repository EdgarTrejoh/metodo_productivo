"""Representación comercial reversible del UUID público de una orden.

El identificador técnico y las correlaciones financieras conservan el UUID original.
"""

import re
import uuid


_ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
_VALUES = {character: index for index, character in enumerate(_ALPHABET)}
_PATTERN = re.compile(r'^MP-([0-7][0-9A-HJKMNP-TV-Z]{4})-([0-9A-HJKMNP-TV-Z]{5})-'
                      r'([0-9A-HJKMNP-TV-Z]{5})-([0-9A-HJKMNP-TV-Z]{5})-'
                      r'([0-9A-HJKMNP-TV-Z]{6})$')


def format_commercial_reference(public_id: uuid.UUID) -> str:
    """Codifica los 128 bits completos en 26 dígitos Crockford, sin truncar."""
    if not isinstance(public_id, uuid.UUID):
        raise TypeError('Se requiere un UUID público.')
    value = public_id.int
    digits = ['0'] * 26
    for position in range(25, -1, -1):
        value, remainder = divmod(value, 32)
        digits[position] = _ALPHABET[remainder]
    groups = (''.join(digits[:5]), ''.join(digits[5:10]),
              ''.join(digits[10:15]), ''.join(digits[15:20]),
              ''.join(digits[20:]))
    return 'MP-' + '-'.join(groups)


def parse_commercial_reference(reference: str) -> uuid.UUID:
    """Acepta únicamente la representación canónica completa y en mayúsculas."""
    if not isinstance(reference, str):
        raise ValueError('Referencia comercial inválida.')
    match = _PATTERN.fullmatch(reference)
    if match is None:
        raise ValueError('Referencia comercial inválida.')
    value = 0
    for character in ''.join(match.groups()):
        value = value * 32 + _VALUES[character]
    if value >= 1 << 128:
        raise ValueError('Referencia comercial fuera de rango.')
    return uuid.UUID(int=value)
