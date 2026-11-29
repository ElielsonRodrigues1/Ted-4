"""Parcela de um contrato (parte de Contrato por composição)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..excecoes import RegraNegocioError, ValidacaoError
from ..util import formatar_brl, para_data, para_decimal
from .enums import SituacaoFinanceira


class Parcela:
    """Valor a receber com vencimento. Só existe dentro de um Contrato."""

    def __init__(self, numero: int, valor, vencimento, valor_pago=0, data_baixa=None):
        if not isinstance(numero, int) or isinstance(numero, bool) or numero < 1:
            raise ValidacaoError("O número da parcela deve ser inteiro maior que zero.")
        self._numero = numero
        self._valor = para_decimal(valor, "valor da parcela")
        if self._valor <= 0:
            raise ValidacaoError("O valor da parcela deve ser maior que zero.")
        self._vencimento = para_data(vencimento, "vencimento")
        self._valor_pago = para_decimal(valor_pago, "valor pago")
        if self._valor_pago < 0 or self._valor_pago > self._valor:
            raise ValidacaoError("O valor pago deve estar entre zero e o valor da parcela.")
        self._data_baixa = para_data(data_baixa, "data da baixa") if data_baixa else None

    # propriedades somente leitura: alterações só passam por baixar()
    @property
    def numero(self) -> int:
        return self._numero

    @property
    def valor(self) -> Decimal:
        return self._valor

    @property
    def vencimento(self) -> date:
        return self._vencimento

    @property
    def valor_pago(self) -> Decimal:
        return self._valor_pago

    @property
    def data_baixa(self):
        return self._data_baixa

    @property
    def saldo(self) -> Decimal:
        return self._valor - self._valor_pago

    def situacao(self, hoje: date | None = None) -> SituacaoFinanceira:
        """Situação financeira calculada na data `hoje`."""
        hoje = hoje or date.today()
        if self.saldo == 0:
            return SituacaoFinanceira.BAIXADO
        if self._vencimento < hoje:
            return SituacaoFinanceira.VENCIDO
        if self._valor_pago > 0:
            return SituacaoFinanceira.BAIXADO_PARCIALMENTE
        return SituacaoFinanceira.A_VENCER

    def baixar(self, valor, data=None) -> None:
        """Registra um recebimento (total ou parcial)."""
        valor = para_decimal(valor, "valor da baixa")
        if valor <= 0:
            raise ValidacaoError("O valor da baixa deve ser maior que zero.")
        if valor > self.saldo:
            raise RegraNegocioError(
                f"Baixa de {formatar_brl(valor)} excede o saldo da parcela "
                f"{self._numero} ({formatar_brl(self.saldo)})."
            )
        self._valor_pago += valor
        self._data_baixa = para_data(data, "data da baixa") if data else date.today()

    def __str__(self) -> str:
        return (f"Parcela {self._numero}: {formatar_brl(self._valor)} "
                f"venc. {self._vencimento:%d/%m/%Y} (saldo {formatar_brl(self.saldo)})")

    def __repr__(self) -> str:
        return f"Parcela(numero={self._numero}, valor={self._valor}, vencimento={self._vencimento.isoformat()})"

    def to_dict(self) -> dict:
        return {
            "numero": self._numero,
            "valor": str(self._valor),
            "vencimento": self._vencimento.isoformat(),
            "valor_pago": str(self._valor_pago),
            "data_baixa": self._data_baixa.isoformat() if self._data_baixa else None,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Parcela":
        return cls(d["numero"], d["valor"], d["vencimento"], d.get("valor_pago", 0), d.get("data_baixa"))
