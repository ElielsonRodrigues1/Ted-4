"""Carga inicial: cria data/clientes.json e data/contratos.json a partir de data/dados_iniciais.json.

Uso:  python scripts/seed.py [--dados PASTA] [--forcar]
"""
import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from bazzan.cli import criar_servico  # noqa: E402
from bazzan.excecoes import BazzanError  # noqa: E402
from bazzan.models import Cliente  # noqa: E402


def carregar(pasta: Path, forcar: bool) -> None:
    origem = pasta / "dados_iniciais.json"
    destinos = [pasta / "clientes.json", pasta / "contratos.json"]
    existentes = [d for d in destinos if d.exists()]
    if existentes and not forcar:
        sys.exit(f"Já existem dados em {pasta}. Use --forcar para recriá-los (os atuais serão apagados).")
    for d in existentes:
        d.unlink()
    with open(origem, "r", encoding="utf-8") as arquivo:
        inicial = json.load(arquivo)
    servico = criar_servico(pasta, backup=False)
    for c in inicial["clientes"]:
        servico.cadastrar_cliente(Cliente.from_dict(c))
    for c in inicial["contratos"]:
        servico.cadastrar_contrato(c["codigo"], c["cliente"], c["descricao"], c["valor_total"],
                                   c["data_inicio"], c["quantidade_parcelas"], c["primeiro_vencimento"])
        for b in c.get("baixas", []):
            servico.baixar_parcela(c["codigo"], b["parcela"], b["valor"], b["data"])
        if c.get("acao"):
            servico.alterar_situacao(c["codigo"], c["acao"])
    print(f"{len(inicial['clientes'])} cliente(s) e {len(inicial['contratos'])} contrato(s) carregados em {pasta}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dados", default=str(RAIZ / "data"), help="pasta de dados (padrão: data/)")
    parser.add_argument("--forcar", action="store_true", help="apaga os dados atuais e recarrega")
    args = parser.parse_args()
    try:
        carregar(Path(args.dados), args.forcar)
    except (BazzanError, OSError, KeyError) as erro:
        sys.exit(f"[ERRO] {erro}")
