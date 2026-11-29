"""Testes das classes de domínio: Cliente (PF/PJ), Parcela e Contrato."""
import unittest
from datetime import date
from decimal import Decimal

from bazzan.excecoes import NaoEncontradoError, RegraNegocioError, ValidacaoError
from bazzan.models import (Cliente, ClientePF, ClientePJ, Contrato, Parcela,
                           SituacaoAdministrativa, SituacaoFinanceira)

CPF_OK = "123.456.789-09"
CNPJ_OK = "11.222.333/0001-81"
HOJE = date(2026, 11, 27)


def contrato_exemplo(valor="1000.00", parcelas=3, inicio="2026-11-01", venc="2026-11-10"):
    cliente = ClientePF("Ana Souza", CPF_OK)
    contrato = Contrato("CT-1", cliente, "Consultoria", valor, inicio)
    contrato.gerar_parcelas(parcelas, venc)
    return contrato


class TestCliente(unittest.TestCase):
    def test_cliente_e_abstrato(self):
        with self.assertRaises(TypeError):
            Cliente("X", CPF_OK)

    def test_cpf_valido_e_formatado(self):
        c = ClientePF("Ana", CPF_OK)
        self.assertEqual(c.documento, "12345678909")
        self.assertEqual(c.documento_formatado(), "123.456.789-09")

    def test_cnpj_valido_e_formatado(self):
        c = ClientePJ("Empresa", CNPJ_OK)
        self.assertEqual(c.documento_formatado(), "11.222.333/0001-81")

    def test_documentos_invalidos(self):
        for doc in ("123.456.789-00", "111.111.111-11", "123"):
            with self.assertRaises(ValidacaoError):
                ClientePF("Ana", doc)
        with self.assertRaises(ValidacaoError):
            ClientePJ("Empresa", "11.222.333/0001-80")

    def test_polimorfismo_do_rotulo_e_str(self):
        pf, pj = ClientePF("Ana", CPF_OK), ClientePJ("Empresa", CNPJ_OK)
        self.assertEqual([c.rotulo_documento for c in (pf, pj)], ["CPF", "CNPJ"])
        self.assertEqual(str(pf), "Ana (CPF 123.456.789-09)")
        self.assertEqual(str(pj), "Empresa (CNPJ 11.222.333/0001-81)")

    def test_encapsulamento_nome_e_email(self):
        c = ClientePF("Ana", CPF_OK)
        with self.assertRaises(ValidacaoError):
            c.nome = "   "
        with self.assertRaises(ValidacaoError):
            c.email = "sem-arroba"
        c.nome = "  Ana Maria  "
        self.assertEqual(c.nome, "Ana Maria")

    def test_igualdade_e_hash(self):
        a, b = ClientePF("Ana", CPF_OK), ClientePF("Outro Nome", "12345678909")
        self.assertEqual(a, b)
        self.assertEqual(len({a, b}), 1)
        self.assertNotEqual(a, "12345678909")

    def test_repr(self):
        self.assertIn("ClientePF", repr(ClientePF("Ana", CPF_OK)))

    def test_from_dict_escolhe_subclasse(self):
        pj = Cliente.from_dict(ClientePJ("Empresa", CNPJ_OK).to_dict())
        self.assertIsInstance(pj, ClientePJ)
        with self.assertRaises(ValidacaoError):
            Cliente.from_dict({"tipo": "XX", "nome": "a", "documento": "1"})


class TestParcela(unittest.TestCase):
    def test_situacoes(self):
        p = Parcela(1, "100.00", "2026-12-01")
        self.assertIs(p.situacao(HOJE), SituacaoFinanceira.A_VENCER)
        p.baixar("40.00", "2026-11-20")
        self.assertIs(p.situacao(HOJE), SituacaoFinanceira.BAIXADO_PARCIALMENTE)
        self.assertIs(p.situacao(date(2026, 12, 2)), SituacaoFinanceira.VENCIDO)
        p.baixar("60.00", "2026-11-21")
        self.assertIs(p.situacao(date(2026, 12, 2)), SituacaoFinanceira.BAIXADO)

    def test_vence_hoje_ainda_nao_esta_vencida(self):
        self.assertIs(Parcela(1, 10, HOJE).situacao(HOJE), SituacaoFinanceira.A_VENCER)

    def test_baixa_acima_do_saldo_e_rejeitada(self):
        p = Parcela(1, "100.00", "2026-12-01")
        with self.assertRaises(RegraNegocioError):
            p.baixar("100.01")
        self.assertEqual(p.valor_pago, Decimal("0.00"))

    def test_valores_invalidos(self):
        for valor in (0, -5, "abc", True):
            with self.assertRaises(ValidacaoError):
                Parcela(1, valor, "2026-12-01")
        with self.assertRaises(ValidacaoError):
            Parcela(1, 10, "01/12/2026")
        with self.assertRaises(ValidacaoError):
            Parcela(1, 10, "2026-12-01").baixar(0)

    def test_dinheiro_usa_decimal_sem_erro_de_ponto_flutuante(self):
        p = Parcela(1, "0.30", "2026-12-01")
        p.baixar("0.10")
        p.baixar("0.20")
        self.assertEqual(p.saldo, Decimal("0.00"))

    def test_serializacao_ida_e_volta(self):
        p = Parcela(2, "50.50", "2026-12-01", "10.00", "2026-11-20")
        q = Parcela.from_dict(p.to_dict())
        self.assertEqual(q.to_dict(), p.to_dict())


class TestContrato(unittest.TestCase):
    def test_gera_parcelas_e_resto_vai_para_a_ultima(self):
        c = contrato_exemplo("1000.00", 3)
        self.assertEqual([p.valor for p in c.parcelas],
                         [Decimal("333.33"), Decimal("333.33"), Decimal("333.34")])
        self.assertEqual(sum(p.valor for p in c.parcelas), c.valor_total)

    def test_vencimentos_mensais_respeitam_fim_de_mes(self):
        c = contrato_exemplo("300.00", 3, "2027-01-01", "2027-01-31")
        self.assertEqual([p.vencimento for p in c.parcelas],
                         [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31)])

    def test_len_str_repr(self):
        c = contrato_exemplo()
        self.assertEqual(len(c), 3)
        self.assertTrue(c)
        self.assertIn("R$ 1.000,00 em 3x", str(c))
        self.assertIn("CT-1", repr(c))

    def test_contrato_sem_parcelas_continua_verdadeiro(self):
        self.assertTrue(Contrato("CT-2", ClientePF("Ana", CPF_OK), "x", 10, "2026-11-01"))

    def test_igualdade_por_codigo(self):
        a = contrato_exemplo()
        b = Contrato("CT-1", ClientePJ("Empresa", CNPJ_OK), "Outro", 5, "2026-01-01")
        self.assertEqual(a, b)

    def test_parcelas_nao_podem_ser_alteradas_por_fora(self):
        c = contrato_exemplo()
        self.assertIsInstance(c.parcelas, tuple)
        with self.assertRaises(AttributeError):
            c.valor_total = 1

    def test_nao_gera_parcelas_duas_vezes_nem_vencimento_anterior_ao_inicio(self):
        c = contrato_exemplo()
        with self.assertRaises(RegraNegocioError):
            c.gerar_parcelas(2, "2026-12-01")
        novo = Contrato("CT-3", ClientePF("Ana", CPF_OK), "x", 100, "2026-11-10")
        with self.assertRaises(RegraNegocioError):
            novo.gerar_parcelas(2, "2026-11-01")

    def test_parcelas_inconsistentes_sao_rejeitadas(self):
        cliente = ClientePF("Ana", CPF_OK)
        with self.assertRaises(ValidacaoError):
            Contrato("CT-4", cliente, "x", 100, "2026-11-01", parcelas=[Parcela(1, 90, "2026-12-01")])
        with self.assertRaises(ValidacaoError):
            Contrato("CT-4", cliente, "x", 100, "2026-11-01", parcelas=[Parcela(2, 100, "2026-12-01")])

    def test_validacoes_de_atributos(self):
        cliente = ClientePF("Ana", CPF_OK)
        with self.assertRaises(ValidacaoError):
            Contrato("", cliente, "x", 100, "2026-11-01")
        with self.assertRaises(ValidacaoError):
            Contrato("C", "não é cliente", "x", 100, "2026-11-01")
        with self.assertRaises(ValidacaoError):
            Contrato("C", cliente, "x", 0, "2026-11-01")
        with self.assertRaises(ValidacaoError):
            Contrato("C", cliente, "x", 100, "2026-11-01", situacao="inexistente")

    def test_situacao_financeira_do_contrato(self):
        c = contrato_exemplo("300.00", 3, "2026-11-01", "2026-12-01")
        self.assertIs(c.situacao_financeira(HOJE), SituacaoFinanceira.A_VENCER)
        c.baixar_parcela(1, "100.00", HOJE)
        self.assertIs(c.situacao_financeira(HOJE), SituacaoFinanceira.BAIXADO_PARCIALMENTE)
        self.assertIs(c.situacao_financeira(date(2027, 1, 15)), SituacaoFinanceira.VENCIDO)
        for n in (2, 3):
            c.baixar_parcela(n, "100.00", HOJE)
        self.assertIs(c.situacao_financeira(date(2027, 1, 15)), SituacaoFinanceira.BAIXADO)

    def test_baixar_parcela_inexistente(self):
        with self.assertRaises(NaoEncontradoError):
            contrato_exemplo().baixar_parcela(9, 10)

    def test_situacao_administrativa_independe_da_financeira(self):
        c = contrato_exemplo()
        c.suspender()
        self.assertIs(c.situacao, SituacaoAdministrativa.SUSPENSO)
        self.assertIs(c.situacao_financeira(HOJE), SituacaoFinanceira.VENCIDO)

    def test_contrato_suspenso_nao_aceita_baixa(self):
        c = contrato_exemplo()
        c.suspender()
        with self.assertRaises(RegraNegocioError):
            c.baixar_parcela(1, 10)
        c.reativar()
        c.baixar_parcela(1, 10)

    def test_transicoes_invalidas(self):
        c = contrato_exemplo()
        with self.assertRaises(RegraNegocioError):
            c.reativar()          # só suspenso pode ser reativado
        with self.assertRaises(RegraNegocioError):
            c.encerrar()          # há saldo em aberto
        c.cancelar()
        for acao in (c.cancelar, c.suspender, c.encerrar):
            with self.assertRaises(RegraNegocioError):
                acao()

    def test_encerrar_quando_tudo_baixado(self):
        c = contrato_exemplo("100.00", 1)
        c.baixar_parcela(1, "100.00", HOJE)
        c.encerrar()
        self.assertIs(c.situacao, SituacaoAdministrativa.ENCERRADO)

    def test_serializacao_ida_e_volta(self):
        c = contrato_exemplo()
        c.baixar_parcela(1, "100.00", "2026-11-15")
        c.suspender()
        copia = Contrato.from_dict(c.to_dict(), c.cliente)
        self.assertEqual(copia.to_dict(), c.to_dict())
        self.assertEqual(copia.valor_pago, Decimal("100.00"))


if __name__ == "__main__":
    unittest.main()
