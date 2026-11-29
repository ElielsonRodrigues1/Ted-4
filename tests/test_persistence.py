"""Testes da persistência: arquivos JSON (backup, atomicidade, erros) e repositórios."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bazzan.excecoes import NaoEncontradoError, PersistenciaError, RegraNegocioError
from bazzan.models import ClientePF, ClientePJ, Contrato
from bazzan.persistence import (RepositorioClientes, RepositorioContratos, criar_backup,
                                gravar_json, ler_json)

CPF = "12345678909"
CNPJ = "11222333000181"


class TestArquivos(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.pasta = Path(self._tmp.name)
        self.arquivo = self.pasta / "dados.json"

    def test_gravar_e_ler_preserva_acentos(self):
        gravar_json(self.arquivo, [{"nome": "João Araújo"}])
        self.assertEqual(ler_json(self.arquivo), [{"nome": "João Araújo"}])
        self.assertIn("João", self.arquivo.read_text(encoding="utf-8"))

    def test_arquivo_novo_nao_gera_backup(self):
        self.assertIsNone(gravar_json(self.arquivo, []))
        self.assertFalse((self.pasta / "backups").exists())

    def test_alteracao_gera_backup_com_conteudo_original(self):
        gravar_json(self.arquivo, [1])
        original = self.arquivo.read_bytes()
        backup = gravar_json(self.arquivo, [1, 2])
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(ler_json(self.arquivo), [1, 2])

    def test_cada_alteracao_gera_um_novo_backup(self):
        gravar_json(self.arquivo, [0])
        for i in (1, 2, 3):
            gravar_json(self.arquivo, [i])
        self.assertEqual(len(list((self.pasta / "backups").iterdir())), 3)

    def test_falha_no_backup_cancela_gravacao(self):
        gravar_json(self.arquivo, ["original"])
        (self.pasta / "backups").write_text("sou um arquivo, não uma pasta")
        with self.assertRaises(PersistenciaError):
            gravar_json(self.arquivo, ["novo"])
        self.assertEqual(ler_json(self.arquivo), ["original"])

    def test_falha_na_substituicao_nao_corrompe_original_nem_deixa_temporario(self):
        gravar_json(self.arquivo, ["original"])
        with mock.patch("bazzan.persistence.arquivos.os.replace", side_effect=OSError("disco cheio")):
            with self.assertRaises(PersistenciaError):
                gravar_json(self.arquivo, ["novo"])
        self.assertEqual(ler_json(self.arquivo), ["original"])
        self.assertFalse(self.arquivo.with_name("dados.json.tmp").exists())

    def test_arquivo_inexistente(self):
        with self.assertRaises(PersistenciaError) as ctx:
            ler_json(self.pasta / "nao_existe.json")
        self.assertIn("não encontrado", str(ctx.exception))

    def test_padrao_para_arquivo_inexistente(self):
        self.assertEqual(ler_json(self.pasta / "nao_existe.json", padrao=[]), [])

    def test_json_invalido_informa_linha_e_coluna(self):
        self.arquivo.write_text('[\n  {"a": 1,}\n]', encoding="utf-8")
        with self.assertRaises(PersistenciaError) as ctx:
            ler_json(self.arquivo)
        self.assertIn("linha 2", str(ctx.exception))

    def test_codificacao_invalida(self):
        self.arquivo.write_bytes('["João"]'.encode("latin-1"))
        with self.assertRaises(PersistenciaError) as ctx:
            ler_json(self.arquivo)
        self.assertIn("UTF-8", str(ctx.exception))

    def test_pasta_no_lugar_de_arquivo(self):
        with self.assertRaises(PersistenciaError):
            ler_json(self.pasta)

    def test_permissao_negada(self):
        self.arquivo.write_text("[]", encoding="utf-8")
        with mock.patch("builtins.open", side_effect=PermissionError):
            with self.assertRaises(PersistenciaError) as ctx:
                ler_json(self.arquivo)
        self.assertIn("permissão", str(ctx.exception))

    def test_criar_backup_de_arquivo_inexistente_devolve_none(self):
        self.assertIsNone(criar_backup(self.pasta / "nada.json"))


class TestRepositorios(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.pasta = Path(self._tmp.name)
        self.clientes = RepositorioClientes(self.pasta / "clientes.json")
        self.contratos = RepositorioContratos(self.pasta / "contratos.json", self.clientes)

    def _contrato(self, codigo="CT-1", cliente=None):
        c = Contrato(codigo, cliente or ClientePF("Ana", CPF), "Consultoria", "300.00", "2026-11-01")
        c.gerar_parcelas(3, "2026-12-01")
        return c

    def test_crud_de_clientes(self):
        ana, empresa = ClientePF("Ana", CPF), ClientePJ("Empresa", CNPJ)
        self.clientes.adicionar(ana)
        self.clientes.adicionar(empresa)
        self.assertEqual(len(self.clientes), 2)
        self.assertEqual(self.clientes.obter(CNPJ), empresa)
        ana.nome = "Ana Maria"
        self.clientes.atualizar(ana)
        self.assertEqual(self.clientes.obter(CPF).nome, "Ana Maria")
        self.clientes.remover(CPF)
        self.assertFalse(self.clientes.existe(CPF))

    def test_polimorfismo_na_recuperacao(self):
        self.clientes.adicionar(ClientePJ("Empresa", CNPJ))
        self.assertIsInstance(self.clientes.listar()[0], ClientePJ)

    def test_chave_duplicada_e_inexistente(self):
        self.clientes.adicionar(ClientePF("Ana", CPF))
        with self.assertRaises(RegraNegocioError):
            self.clientes.adicionar(ClientePF("Outra", CPF))
        for operacao in (lambda: self.clientes.obter("0"), lambda: self.clientes.remover("0"),
                         lambda: self.clientes.atualizar(ClientePJ("X", CNPJ))):
            with self.assertRaises(NaoEncontradoError):
                operacao()

    def test_dados_permanecem_apos_reabrir(self):
        self.clientes.adicionar(ClientePF("Ana", CPF))
        contrato = self._contrato()
        self.contratos.adicionar(contrato)
        contrato.baixar_parcela(1, "100.00", "2026-11-20")
        self.contratos.atualizar(contrato)
        # "reinicia" a aplicação: novas instâncias lendo os mesmos arquivos
        clientes2 = RepositorioClientes(self.pasta / "clientes.json")
        contratos2 = RepositorioContratos(self.pasta / "contratos.json", clientes2)
        recuperado = contratos2.obter("CT-1")
        self.assertEqual(recuperado.cliente.nome, "Ana")
        self.assertEqual(len(recuperado), 3)
        self.assertEqual(str(recuperado.valor_pago), "100.00")

    def test_atualizacao_gera_backup(self):
        self.clientes.adicionar(ClientePF("Ana", CPF))
        self.clientes.adicionar(ClientePJ("Empresa", CNPJ))
        self.assertEqual(len(list((self.pasta / "backups").iterdir())), 1)

    def test_contrato_com_cliente_inexistente_no_arquivo(self):
        self.clientes.adicionar(ClientePF("Ana", CPF))
        self.contratos.adicionar(self._contrato())
        self.clientes.remover(CPF)
        with self.assertRaises(PersistenciaError):
            self.contratos.listar()

    def test_estrutura_invalida_no_arquivo(self):
        (self.pasta / "clientes.json").write_text('{"nao": "e lista"}', encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            self.clientes.listar()

    def test_registro_invalido_no_arquivo(self):
        (self.pasta / "clientes.json").write_text(
            json.dumps([{"tipo": "PF", "nome": "Ana", "documento": "123"}]), encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            self.clientes.listar()


if __name__ == "__main__":
    unittest.main()
