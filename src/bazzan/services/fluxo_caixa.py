"""Fluxo de caixa projetado a partir das parcelas dos contratos ativos."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Iterable

from ..models import Contrato, SituacaoAdministrativa
from ..util import somar_meses

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class LinhaFluxo:
    mes: str          # "AAAA-MM"
    previsto: Decimal  # soma dos valores das parcelas com vencimento no mês
    recebido: Decimal  # já baixado dessas parcelas
    a_vencer: Decimal  # saldo ainda não vencido
    vencido: Decimal   # saldo vencido (inadimplência)
    acumulado: Decimal  # saldo (a vencer + vencido) acumulado até o mês


class FluxoCaixaProjetado:
    """Agrega (relação de agregação) contratos; não é dono deles."""

    def __init__(self, contratos: Iterable[Contrato]):
        self._contratos = list(contratos)

    def projetar(self, hoje: date | None = None) -> list[LinhaFluxo]:
        hoje = hoje or date.today()
        meses: dict[tuple[int, int], list[Decimal]] = {}
        for contrato in self._contratos:
            if contrato.situacao is not SituacaoAdministrativa.ATIVO:
                continue  # suspensos, encerrados e cancelados não entram na projeção
            for p in contrato.parcelas:
                acc = meses.setdefault((p.vencimento.year, p.vencimento.month), [ZERO] * 4)
                acc[0] += p.valor
                acc[1] += p.valor_pago
                if p.vencimento < hoje:
                    acc[3] += p.saldo
                else:
                    acc[2] += p.saldo
        if not meses:
            return []
        primeiro, ultimo = min(meses), max(meses)
        linhas, acumulado = [], ZERO
        atual = date(primeiro[0], primeiro[1], 1)
        while (atual.year, atual.month) <= ultimo:
            previsto, recebido, a_vencer, vencido = meses.get((atual.year, atual.month), [ZERO] * 4)
            acumulado += a_vencer + vencido
            linhas.append(LinhaFluxo(f"{atual:%Y-%m}", previsto, recebido, a_vencer, vencido, acumulado))
            atual = somar_meses(atual, 1)
        return linhas
