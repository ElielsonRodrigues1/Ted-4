"""Contrato: agregado raiz que compõe suas parcelas."""
from __future__ import annotations

from datetime import date
from decimal import ROUND_DOWN, Decimal

from ..excecoes import NaoEncontradoError, RegraNegocioError, ValidacaoError
from ..util import formatar_brl, para_data, para_decimal, somar_meses
from .cliente import Cliente
from .enums import SituacaoAdministrativa, SituacaoFinanceira
from .parcela import Parcela


class Contrato:
    """Contrato de um Cliente, com valor total dividido em Parcelas.

    - Associação com Cliente (referência; o cliente existe sem o contrato).
    - Composição com Parcela (as parcelas nascem e morrem com o contrato).
    - Situação administrativa (ativo/suspenso/...) é um atributo;
      a situação financeira é calculada a partir das parcelas.
    """

    def __init__(self, codigo: str, cliente: Cliente, descricao: str, valor_total,
                 data_inicio, situacao=SituacaoAdministrativa.ATIVO, parcelas=None):
        self.codigo = codigo
        self.cliente = cliente
        self.descricao = descricao
        self._valor_total = para_decimal(valor_total, "valor total")
        if self._valor_total <= 0:
            raise ValidacaoError("O valor total do contrato deve ser maior que zero.")
        self._data_inicio = para_data(data_inicio, "data de início")
        try:
            self._situacao = SituacaoAdministrativa(situacao)
        except ValueError:
            raise ValidacaoError(f"Situação administrativa inválida: {situacao!r}.") from None
        self._parcelas: list[Parcela] = []
        if parcelas:
            self._definir_parcelas(list(parcelas))

    # --- encapsulamento ----------------------------------------------------
    @property
    def codigo(self) -> str:
        return self._codigo

    @codigo.setter
    def codigo(self, valor: str) -> None:
        valor = (valor or "").strip()
        if not valor:
            raise ValidacaoError("O código do contrato não pode ser vazio.")
        self._codigo = valor

    @property
    def cliente(self) -> Cliente:
        return self._cliente

    @cliente.setter
    def cliente(self, valor: Cliente) -> None:
        if not isinstance(valor, Cliente):
            raise ValidacaoError("O contrato precisa de um cliente válido.")
        self._cliente = valor

    @property
    def descricao(self) -> str:
        return self._descricao

    @descricao.setter
    def descricao(self, valor: str) -> None:
        valor = (valor or "").strip()
        if not valor:
            raise ValidacaoError("A descrição do contrato não pode ser vazia.")
        self._descricao = valor

    @property
    def valor_total(self) -> Decimal:
        return self._valor_total

    @property
    def data_inicio(self) -> date:
        return self._data_inicio

    @property
    def situacao(self) -> SituacaoAdministrativa:
        return self._situacao

    @property
    def parcelas(self) -> tuple[Parcela, ...]:
        """Visão imutável: parcelas só mudam por métodos do contrato."""
        return tuple(self._parcelas)

    @property
    def valor_pago(self) -> Decimal:
        return sum((p.valor_pago for p in self._parcelas), Decimal("0.00"))

    @property
    def saldo(self) -> Decimal:
        return self._valor_total - self.valor_pago

    # --- parcelas (composição) --------------------------------------------
    def _definir_parcelas(self, parcelas: list[Parcela]) -> None:
        if [p.numero for p in parcelas] != list(range(1, len(parcelas) + 1)):
            raise ValidacaoError("As parcelas devem ser numeradas em sequência a partir de 1.")
        soma = sum((p.valor for p in parcelas), Decimal("0.00"))
        if soma != self._valor_total:
            raise ValidacaoError(
                f"A soma das parcelas ({formatar_brl(soma)}) difere do valor total "
                f"({formatar_brl(self._valor_total)})."
            )
        self._parcelas = parcelas

    def gerar_parcelas(self, quantidade: int, primeiro_vencimento, intervalo_meses: int = 1) -> None:
        """Divide o valor total em parcelas; o resto de centavos vai para a última."""
        if self._parcelas:
            raise RegraNegocioError("O contrato já possui parcelas.")
        if not isinstance(quantidade, int) or isinstance(quantidade, bool) or quantidade < 1:
            raise ValidacaoError("A quantidade de parcelas deve ser um inteiro maior que zero.")
        if not isinstance(intervalo_meses, int) or intervalo_meses < 1:
            raise ValidacaoError("O intervalo entre parcelas deve ser de pelo menos 1 mês.")
        primeiro = para_data(primeiro_vencimento, "primeiro vencimento")
        if primeiro < self._data_inicio:
            raise RegraNegocioError("O primeiro vencimento não pode ser anterior ao início do contrato.")
        base = (self._valor_total / quantidade).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        parcelas = []
        for i in range(quantidade):
            valor = base if i < quantidade - 1 else self._valor_total - base * (quantidade - 1)
            parcelas.append(Parcela(i + 1, valor, somar_meses(primeiro, i * intervalo_meses)))
        self._definir_parcelas(parcelas)

    def obter_parcela(self, numero: int) -> Parcela:
        for p in self._parcelas:
            if p.numero == numero:
                return p
        raise NaoEncontradoError(f"Parcela {numero} não existe no contrato {self._codigo}.")

    def baixar_parcela(self, numero: int, valor, data=None) -> Parcela:
        if self._situacao is not SituacaoAdministrativa.ATIVO:
            raise RegraNegocioError(
                f"Não é possível baixar parcelas de contrato {self._situacao.value}."
            )
        parcela = self.obter_parcela(numero)
        parcela.baixar(valor, data)
        return parcela

    # --- situação financeira (calculada) ------------------------------------
    def situacao_financeira(self, hoje: date | None = None) -> SituacaoFinanceira:
        hoje = hoje or date.today()
        situacoes = [p.situacao(hoje) for p in self._parcelas]
        if not situacoes:
            return SituacaoFinanceira.A_VENCER
        if all(s is SituacaoFinanceira.BAIXADO for s in situacoes):
            return SituacaoFinanceira.BAIXADO
        if any(s is SituacaoFinanceira.VENCIDO for s in situacoes):
            return SituacaoFinanceira.VENCIDO
        if any(p.valor_pago > 0 for p in self._parcelas):
            return SituacaoFinanceira.BAIXADO_PARCIALMENTE
        return SituacaoFinanceira.A_VENCER

    # --- situação administrativa (máquina de estados) -------------------------
    def suspender(self) -> None:
        if self._situacao is not SituacaoAdministrativa.ATIVO:
            raise RegraNegocioError("Só é possível suspender um contrato ativo.")
        self._situacao = SituacaoAdministrativa.SUSPENSO

    def reativar(self) -> None:
        if self._situacao is not SituacaoAdministrativa.SUSPENSO:
            raise RegraNegocioError("Só é possível reativar um contrato suspenso.")
        self._situacao = SituacaoAdministrativa.ATIVO

    def encerrar(self) -> None:
        if self._situacao is not SituacaoAdministrativa.ATIVO:
            raise RegraNegocioError("Só é possível encerrar um contrato ativo.")
        if not self._parcelas or self.saldo != 0:
            raise RegraNegocioError("Só é possível encerrar um contrato com todas as parcelas baixadas.")
        self._situacao = SituacaoAdministrativa.ENCERRADO

    def cancelar(self) -> None:
        if self._situacao in (SituacaoAdministrativa.ENCERRADO, SituacaoAdministrativa.CANCELADO):
            raise RegraNegocioError(f"Contrato já está {self._situacao.value}.")
        self._situacao = SituacaoAdministrativa.CANCELADO

    # --- métodos especiais ----------------------------------------------------
    def __len__(self) -> int:
        """Quantidade de parcelas."""
        return len(self._parcelas)

    def __bool__(self) -> bool:
        # evita que um contrato sem parcelas seja considerado "falso" por causa do __len__
        return True

    def __str__(self) -> str:
        return (f"Contrato {self._codigo} - {self._cliente.nome} - "
                f"{formatar_brl(self._valor_total)} em {len(self)}x [{self._situacao.value}]")

    def __repr__(self) -> str:
        return f"Contrato(codigo={self._codigo!r}, cliente={self._cliente.documento!r}, valor_total={self._valor_total})"

    def __eq__(self, outro) -> bool:
        if not isinstance(outro, Contrato):
            return NotImplemented
        return self._codigo == outro._codigo

    def __hash__(self) -> int:
        return hash(self._codigo)

    # --- serialização ---------------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "codigo": self._codigo,
            "cliente": self._cliente.documento,
            "descricao": self._descricao,
            "valor_total": str(self._valor_total),
            "data_inicio": self._data_inicio.isoformat(),
            "situacao": self._situacao.value,
            "parcelas": [p.to_dict() for p in self._parcelas],
        }

    @classmethod
    def from_dict(cls, d: dict, cliente: Cliente) -> "Contrato":
        return cls(d["codigo"], cliente, d["descricao"], d["valor_total"], d["data_inicio"],
                   d.get("situacao", "ativo"), [Parcela.from_dict(p) for p in d.get("parcelas", [])])
