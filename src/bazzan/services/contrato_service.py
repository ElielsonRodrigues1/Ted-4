"""Casos de uso: orquestra modelos e repositórios."""
from __future__ import annotations

from datetime import date
from typing import Callable

from ..excecoes import RegraNegocioError, ValidacaoError
from ..models import Cliente, Contrato, SituacaoFinanceira
from ..models.cliente import somente_digitos
from ..persistence import Repositorio
from .fluxo_caixa import FluxoCaixaProjetado, LinhaFluxo

ACOES_ADMINISTRATIVAS = ("suspender", "reativar", "encerrar", "cancelar")


class ContratoService:
    def __init__(self, repo_clientes: Repositorio, repo_contratos: Repositorio,
                 hoje: Callable[[], date] = date.today):
        self.repo_clientes = repo_clientes
        self.repo_contratos = repo_contratos
        self._hoje = hoje

    # --- clientes ------------------------------------------------------------
    def cadastrar_cliente(self, cliente: Cliente) -> Cliente:
        self.repo_clientes.adicionar(cliente)
        return cliente

    def listar_clientes(self) -> list[Cliente]:
        return self.repo_clientes.listar()

    def remover_cliente(self, documento: str) -> None:
        documento = somente_digitos(documento)
        cliente = self.repo_clientes.obter(documento)
        if any(c.cliente == cliente for c in self.repo_contratos.listar()):
            raise RegraNegocioError("Não é possível remover um cliente que possui contratos.")
        self.repo_clientes.remover(documento)

    # --- contratos -----------------------------------------------------------
    def cadastrar_contrato(self, codigo: str, documento_cliente: str, descricao: str, valor_total,
                           data_inicio, quantidade_parcelas: int, primeiro_vencimento) -> Contrato:
        cliente = self.repo_clientes.obter(somente_digitos(documento_cliente))
        contrato = Contrato(codigo, cliente, descricao, valor_total, data_inicio)
        contrato.gerar_parcelas(quantidade_parcelas, primeiro_vencimento)
        self.repo_contratos.adicionar(contrato)
        return contrato

    def obter_contrato(self, codigo: str) -> Contrato:
        return self.repo_contratos.obter(codigo.strip())

    def listar_contratos(self, situacao_financeira: SituacaoFinanceira | None = None) -> list[Contrato]:
        contratos = self.repo_contratos.listar()
        if situacao_financeira is None:
            return contratos
        hoje = self._hoje()
        return [c for c in contratos if c.situacao_financeira(hoje) is situacao_financeira]

    def baixar_parcela(self, codigo: str, numero: int, valor, data=None):
        contrato = self.obter_contrato(codigo)
        parcela = contrato.baixar_parcela(numero, valor, data or self._hoje())
        self.repo_contratos.atualizar(contrato)
        return parcela

    def alterar_situacao(self, codigo: str, acao: str) -> Contrato:
        if acao not in ACOES_ADMINISTRATIVAS:
            raise ValidacaoError(f"Ação inválida: {acao!r}. Use: {', '.join(ACOES_ADMINISTRATIVAS)}.")
        contrato = self.obter_contrato(codigo)
        getattr(contrato, acao)()
        self.repo_contratos.atualizar(contrato)
        return contrato

    def remover_contrato(self, codigo: str) -> None:
        contrato = self.obter_contrato(codigo)
        if contrato.valor_pago > 0:
            raise RegraNegocioError(
                "Contrato com baixas registradas não pode ser removido; cancele-o para preservar o histórico."
            )
        self.repo_contratos.remover(contrato.codigo)

    # --- fluxo de caixa ------------------------------------------------------
    def fluxo_caixa(self) -> list[LinhaFluxo]:
        return FluxoCaixaProjetado(self.repo_contratos.listar()).projetar(self._hoje())
