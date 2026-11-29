"""Funções utilitárias compartilhadas: dinheiro, datas e formatação."""
from __future__ import annotations

import calendar
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .excecoes import ValidacaoError

CENTAVOS = Decimal("0.01")


def para_decimal(valor, campo: str = "valor") -> Decimal:
    """Converte para Decimal com duas casas (dinheiro nunca usa float binário)."""
    if isinstance(valor, bool):
        raise ValidacaoError(f"{campo} inválido: {valor!r}.")
    texto = str(valor).strip()
    if "," in texto and "." not in texto:
        texto = texto.replace(",", ".")
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        raise ValidacaoError(f"{campo} inválido: {valor!r}.") from None
    if not numero.is_finite():
        raise ValidacaoError(f"{campo} inválido: {valor!r}.")
    return numero.quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def para_data(valor, campo: str = "data") -> date:
    """Aceita date ou texto ISO (AAAA-MM-DD)."""
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        try:
            return date.fromisoformat(valor.strip())
        except ValueError:
            pass
    raise ValidacaoError(f"{campo} inválida: {valor!r} (use AAAA-MM-DD).")


def somar_meses(data: date, meses: int) -> date:
    """Soma meses preservando o dia, limitado ao último dia do mês de destino."""
    indice = data.month - 1 + meses
    ano = data.year + indice // 12
    mes = indice % 12 + 1
    dia = min(data.day, calendar.monthrange(ano, mes)[1])
    return date(ano, mes, dia)


def formatar_brl(valor: Decimal) -> str:
    """Formata Decimal como moeda brasileira: R$ 1.234,56."""
    texto = f"{valor:,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")
