"""Interface de linha de comando (menu interativo)."""
from __future__ import annotations

import argparse
from pathlib import Path

from .excecoes import BazzanError
from .models import ClientePF, ClientePJ, SituacaoFinanceira
from .persistence import RepositorioClientes, RepositorioContratos
from .services import ContratoService
from .util import formatar_brl

MENU = """
=== Bazzan - Gestão Financeira de Contratos ===
 1) Cadastrar cliente          6) Baixar parcela
 2) Listar clientes            7) Alterar situação do contrato
 3) Cadastrar contrato         8) Fluxo de caixa projetado
 4) Listar contratos           9) Remover contrato
 5) Detalhar contrato          0) Sair
"""


def criar_servico(pasta, backup: bool = True) -> ContratoService:
    pasta = Path(pasta)
    clientes = RepositorioClientes(pasta / "clientes.json", backup=backup)
    contratos = RepositorioContratos(pasta / "contratos.json", clientes, backup=backup)
    return ContratoService(clientes, contratos)


def _ler(rotulo: str) -> str:
    return input(f"  {rotulo}: ").strip()


def cadastrar_cliente(servico: ContratoService) -> None:
    tipo = _ler("Tipo (PF/PJ)").upper()
    classe = {"PF": ClientePF, "PJ": ClientePJ}.get(tipo)
    if classe is None:
        raise BazzanError("Tipo inválido: informe PF ou PJ.")
    cliente = classe(_ler("Nome"), _ler("CPF" if tipo == "PF" else "CNPJ"), _ler("E-mail (opcional)"))
    servico.cadastrar_cliente(cliente)
    print(f"[OK] Cliente cadastrado: {cliente}")


def listar_clientes(servico: ContratoService) -> None:
    clientes = servico.listar_clientes()
    print("\n".join(f"  {c}" for c in clientes) if clientes else "  Nenhum cliente cadastrado.")


def cadastrar_contrato(servico: ContratoService) -> None:
    contrato = servico.cadastrar_contrato(
        _ler("Código"), _ler("Documento do cliente"), _ler("Descrição"), _ler("Valor total"),
        _ler("Data de início (AAAA-MM-DD)"), _converter_int(_ler("Quantidade de parcelas")),
        _ler("Primeiro vencimento (AAAA-MM-DD)"),
    )
    print(f"[OK] {contrato}")


def _converter_int(texto: str) -> int:
    try:
        return int(texto)
    except ValueError:
        raise BazzanError(f"Número inteiro inválido: {texto!r}.") from None


def listar_contratos(servico: ContratoService) -> None:
    filtro = _ler("Filtrar por situação financeira (baixado/baixado parcialmente/vencido/a vencer; vazio = todas)")
    situacao = None
    if filtro:
        try:
            situacao = SituacaoFinanceira(filtro.lower())
        except ValueError:
            raise BazzanError(f"Situação financeira inválida: {filtro!r}.") from None
    contratos = servico.listar_contratos(situacao)
    if not contratos:
        print("  Nenhum contrato encontrado.")
    for c in contratos:
        print(f"  {c} | financeiro: {c.situacao_financeira().value}")


def detalhar_contrato(servico: ContratoService) -> None:
    c = servico.obter_contrato(_ler("Código"))
    print(f"  {c}\n  Cliente: {c.cliente}\n  Descrição: {c.descricao}")
    print(f"  Pago: {formatar_brl(c.valor_pago)} | Saldo: {formatar_brl(c.saldo)} | "
          f"Financeiro: {c.situacao_financeira().value}")
    for p in c.parcelas:
        print(f"    {p} -> {p.situacao().value}")


def baixar_parcela(servico: ContratoService) -> None:
    codigo = _ler("Código do contrato")
    parcela = servico.baixar_parcela(codigo, _converter_int(_ler("Nº da parcela")), _ler("Valor recebido"),
                                     _ler("Data (AAAA-MM-DD; vazio = hoje)") or None)
    print(f"[OK] {parcela} -> {parcela.situacao().value}")


def alterar_situacao(servico: ContratoService) -> None:
    contrato = servico.alterar_situacao(_ler("Código do contrato"),
                                        _ler("Ação (suspender/reativar/encerrar/cancelar)").lower())
    print(f"[OK] {contrato}")


def fluxo_caixa(servico: ContratoService) -> None:
    linhas = servico.fluxo_caixa()
    if not linhas:
        print("  Sem parcelas em contratos ativos.")
        return
    print(f"  {'Mês':<8}{'Previsto':>16}{'Recebido':>16}{'A vencer':>16}{'Vencido':>16}{'Acumulado':>18}")
    for l in linhas:
        print(f"  {l.mes:<8}{formatar_brl(l.previsto):>16}{formatar_brl(l.recebido):>16}"
              f"{formatar_brl(l.a_vencer):>16}{formatar_brl(l.vencido):>16}{formatar_brl(l.acumulado):>18}")


def remover_contrato(servico: ContratoService) -> None:
    servico.remover_contrato(_ler("Código do contrato"))
    print("[OK] Contrato removido.")


OPCOES = {
    "1": cadastrar_cliente, "2": listar_clientes, "3": cadastrar_contrato, "4": listar_contratos,
    "5": detalhar_contrato, "6": baixar_parcela, "7": alterar_situacao, "8": fluxo_caixa,
    "9": remover_contrato,
}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Gestão financeira de contratos - Bazzan")
    parser.add_argument("--dados", default="data", help="pasta dos arquivos JSON (padrão: data/)")
    args = parser.parse_args(argv)
    servico = criar_servico(args.dados)
    while True:
        print(MENU)
        try:
            opcao = input("Escolha uma opção: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAté logo!")
            return 0
        if opcao == "0":
            print("Até logo!")
            return 0
        acao = OPCOES.get(opcao)
        if acao is None:
            print("[AVISO] Opção inválida.")
            continue
        try:
            acao(servico)
        except BazzanError as erro:
            print(f"[ERRO] {erro}")
        except (EOFError, KeyboardInterrupt):
            print("\n[AVISO] Operação cancelada.")


if __name__ == "__main__":
    raise SystemExit(main())
