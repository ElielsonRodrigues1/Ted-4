"""Testes dos serviços: casos de uso e fluxo de caixa projetado."""
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from bazzan.cli import criar_servico
from bazzan.excecoes import NaoEncontradoError, RegraNegocioError, ValidacaoError
from bazzan.models import ClientePF, ClientePJ, SituacaoFinanceira
from bazzan.services import FluxoCaixaProjetado

HOJE = date(2026, 11, 27)
CPF, CNPJ = "12345678909", "11222333000181"


class BaseServico(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.servico = criar_servico(Path(self._tmp.name))
        self.servico._hoje = lambda: HOJE
        self.servico.cadastrar_cliente(ClientePF("Ana", CPF))
        self.servico.cadastrar_cliente(ClientePJ("Empresa", CNPJ))


class TestContratoService(BaseServico):
    def test_cadastrar_contrato_gera_parcelas_e_persiste(self):
        c = self.servico.cadastrar_contrato("CT-1", "123.456.789-09", "Consultoria", "900.00",
                                            "2026-11-01", 3, "2026-12-01")
        self.assertEqual(len(c), 3)
        self.assertEqual(len(self.servico.obter_contrato("CT-1")), 3)

    def test_cliente_inexistente_e_codigo_duplicado(self):
        with self.assertRaises(NaoEncontradoError):
            self.servico.cadastrar_contrato("CT-1", "00000000000", "x", 10, "2026-11-01", 1, "2026-12-01")
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 10, "2026-11-01", 1, "2026-12-01")
        with self.assertRaises(RegraNegocioError):
            self.servico.cadastrar_contrato("CT-1", CNPJ, "y", 10, "2026-11-01", 1, "2026-12-01")

    def test_contrato_invalido_nao_e_gravado(self):
        with self.assertRaises(ValidacaoError):
            self.servico.cadastrar_contrato("CT-1", CPF, "x", -10, "2026-11-01", 1, "2026-12-01")
        self.assertEqual(self.servico.listar_contratos(), [])

    def test_baixar_parcela_persiste_e_muda_situacao(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", "200.00", "2026-11-01", 2, "2026-12-01")
        self.servico.baixar_parcela("CT-1", 1, "50.00")
        contrato = self.servico.obter_contrato("CT-1")
        self.assertEqual(contrato.valor_pago, Decimal("50.00"))
        self.assertEqual(contrato.parcelas[0].data_baixa, HOJE)
        self.assertIs(contrato.situacao_financeira(HOJE), SituacaoFinanceira.BAIXADO_PARCIALMENTE)

    def test_filtro_por_situacao_financeira(self):
        self.servico.cadastrar_contrato("CT-V", CPF, "x", 100, "2026-09-01", 1, "2026-10-01")
        self.servico.cadastrar_contrato("CT-F", CNPJ, "y", 100, "2026-11-01", 1, "2026-12-15")
        vencidos = self.servico.listar_contratos(SituacaoFinanceira.VENCIDO)
        self.assertEqual([c.codigo for c in vencidos], ["CT-V"])

    def test_alterar_situacao_administrativa(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 100, "2026-11-01", 1, "2026-12-01")
        self.assertEqual(self.servico.alterar_situacao("CT-1", "suspender").situacao.value, "suspenso")
        self.assertEqual(self.servico.obter_contrato("CT-1").situacao.value, "suspenso")
        with self.assertRaises(ValidacaoError):
            self.servico.alterar_situacao("CT-1", "explodir")
        with self.assertRaises(RegraNegocioError):
            self.servico.alterar_situacao("CT-1", "encerrar")

    def test_remover_contrato_sem_baixas(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 100, "2026-11-01", 1, "2026-12-01")
        self.servico.remover_contrato("CT-1")
        with self.assertRaises(NaoEncontradoError):
            self.servico.obter_contrato("CT-1")

    def test_contrato_com_baixa_nao_pode_ser_removido(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 100, "2026-11-01", 1, "2026-12-01")
        self.servico.baixar_parcela("CT-1", 1, 10)
        with self.assertRaises(RegraNegocioError):
            self.servico.remover_contrato("CT-1")

    def test_cliente_com_contrato_nao_pode_ser_removido(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 100, "2026-11-01", 1, "2026-12-01")
        with self.assertRaises(RegraNegocioError):
            self.servico.remover_cliente(CPF)
        self.servico.remover_cliente(CNPJ)
        self.assertEqual(len(self.servico.listar_clientes()), 1)


class TestFluxoCaixa(BaseServico):
    def test_sem_contratos_devolve_lista_vazia(self):
        self.assertEqual(self.servico.fluxo_caixa(), [])

    def test_projecao_por_mes_com_vencido_e_acumulado(self):
        # 3 parcelas de 100: out (vencida), nov (vence 30/11), dez
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 300, "2026-10-01", 3, "2026-10-10")
        self.servico.baixar_parcela("CT-1", 1, 40)
        linhas = {l.mes: l for l in self.servico.fluxo_caixa()}
        self.assertEqual(list(linhas), ["2026-10", "2026-11", "2026-12"])
        out, nov, dez = linhas["2026-10"], linhas["2026-11"], linhas["2026-12"]
        self.assertEqual((out.previsto, out.recebido, out.vencido, out.a_vencer),
                         (Decimal("100.00"), Decimal("40.00"), Decimal("60.00"), Decimal("0.00")))
        self.assertEqual(nov.vencido, Decimal("100.00"))   # venceu em 10/11, antes de 27/11
        self.assertEqual(dez.a_vencer, Decimal("100.00"))
        self.assertEqual(dez.acumulado, Decimal("260.00"))

    def test_meses_sem_parcelas_aparecem_zerados(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 200, "2026-11-01", 2, "2026-12-01")
        self.servico.cadastrar_contrato("CT-2", CNPJ, "y", 100, "2026-11-01", 1, "2027-03-01")
        meses = [l.mes for l in self.servico.fluxo_caixa()]
        self.assertEqual(meses, ["2026-12", "2027-01", "2027-02", "2027-03"])

    def test_contratos_nao_ativos_ficam_fora(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 100, "2026-11-01", 1, "2026-12-01")
        self.servico.cadastrar_contrato("CT-2", CNPJ, "y", 500, "2026-11-01", 1, "2026-12-01")
        self.servico.alterar_situacao("CT-2", "suspender")
        total = sum(l.previsto for l in self.servico.fluxo_caixa())
        self.assertEqual(total, Decimal("100.00"))

    def test_fluxo_aceita_qualquer_iteravel_de_contratos(self):
        self.servico.cadastrar_contrato("CT-1", CPF, "x", 100, "2026-11-01", 1, "2026-12-01")
        gerador = (c for c in self.servico.listar_contratos())
        self.assertEqual(len(FluxoCaixaProjetado(gerador).projetar(HOJE)), 1)


if __name__ == "__main__":
    unittest.main()
