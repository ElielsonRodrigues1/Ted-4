"""Enumerações de situação do contrato."""
from enum import Enum


class SituacaoFinanceira(str, Enum):
    """Situação financeira de uma parcela ou do contrato (calculada)."""

    BAIXADO = "baixado"
    BAIXADO_PARCIALMENTE = "baixado parcialmente"
    VENCIDO = "vencido"
    A_VENCER = "a vencer"


class SituacaoAdministrativa(str, Enum):
    """Situação administrativa do contrato (independente da financeira)."""

    ATIVO = "ativo"
    SUSPENSO = "suspenso"
    ENCERRADO = "encerrado"
    CANCELADO = "cancelado"
