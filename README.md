<<<<<<< HEAD
# Ted-4
Sistema Orientado a Objetos com Testes de Unidade
Grupo composto pelos alunos Elielson Rodrigues,Luis Henrique, Victor Guilherme e Carlos victo.
=======
# Sistema de Gestão Financeira de Contratos – Bazzan

TED 04 – Projeto Integrador (Algoritmos e Programação Avançada, prof. Alex Rogaleski Marques),
continuação do projeto de Análise e Engenharia de Sistemas (TED 03).

Sistema em Python, orientado a objetos, para a **Bazzan (contabilidade e consultoria)**
controlar **contratos de clientes**, suas **parcelas** e o **fluxo de caixa projetado**.
A situação *administrativa* do contrato (ativo, suspenso, encerrado, cancelado) é independente
da situação *financeira* (baixado, baixado parcialmente, vencido, a vencer), que é calculada
a partir das parcelas.

## Integrantes

- Luis Henrique de Souza Alves
- Elielson Rodrigues do Nascimento
- Victor Guilherme Matias Silva
- Carlos Victor Guimarães Nunes

## Requisitos

- Python **3.10 ou superior**
- Nenhuma dependência externa (apenas biblioteca padrão). `pytest` é opcional para os testes.

## Instalação e execução

```bash
git clone <URL-DO-REPOSITORIO>
cd bazzan

# (opcional) instalar como pacote, habilitando o comando `bazzan`
pip install -e .

# carga inicial: cria data/clientes.json e data/contratos.json a partir de data/dados_iniciais.json
python scripts/seed.py

# iniciar a aplicação (menu no terminal)
python main.py            # sem instalar
# ou: bazzan              # após `pip install -e .`
# ou: python -m bazzan    # após `pip install -e .`
```

Para usar outra pasta de dados: `python main.py --dados minha_pasta`.
Para recriar a carga inicial do zero: `python scripts/seed.py --forcar`.

## Executar os testes

```bash
python -m unittest -v        # biblioteca padrão, a partir da raiz do projeto
# ou, se tiver pytest:
pip install pytest && pytest
```

A suíte tem 66 testes (modelos, persistência e serviços) e deve terminar com 100% de aprovação.

## Estrutura

```
bazzan/
├── README.md
├── pyproject.toml / requirements.txt
├── main.py                      # atalho para iniciar o menu
├── src/bazzan/
│   ├── models/                  # Cliente (abstrata), ClientePF, ClientePJ, Contrato, Parcela, enums
│   ├── services/                # ContratoService, FluxoCaixaProjetado
│   ├── persistence/             # arquivos JSON (backup + gravação atômica) e repositórios
│   ├── excecoes.py              # hierarquia de exceções do domínio
│   ├── util.py                  # dinheiro (Decimal), datas, formatação
│   └── cli.py                   # menu interativo
├── tests/                       # test_models.py, test_services.py, test_persistence.py
├── data/dados_iniciais.json     # carga inicial (clientes e contratos de exemplo)
├── scripts/seed.py              # aplica a carga inicial
└── docs/RASTREABILIDADE.md      # requisitos → UML → código → testes, e registro de alterações
```

## Persistência

Arquivos JSON em `data/` (`clientes.json`, `contratos.json`), acessados por repositórios
(`RepositorioClientes`, `RepositorioContratos`) que implementam o mesmo CRUD abstrato
(`Repositorio`). Toda gravação:

1. cria um **backup** datado em `data/backups/` (se a cópia falhar, a gravação é cancelada);
2. escreve em arquivo temporário e substitui o original com `os.replace` (**gravação atômica**);
3. traduz erros de E/S (arquivo inexistente, permissão, JSON inválido, codificação) em
   `PersistenciaError` com mensagem clara.

O contrato guarda apenas o documento do cliente (associação por referência); as parcelas
são gravadas dentro do contrato (composição).

## Regras de negócio principais

- Valores em `Decimal` (sem erro de ponto flutuante); o resto de centavos da divisão vai para a última parcela.
- A soma das parcelas é sempre igual ao valor total do contrato.
- Baixa não pode exceder o saldo da parcela; só contratos **ativos** aceitam baixa.
- Situação financeira do contrato: *baixado* (tudo pago) > *vencido* (alguma parcela vencida com saldo) > *baixado parcialmente* (houve pagamento) > *a vencer*.
- Transições administrativas: suspender (ativo) · reativar (suspenso) · encerrar (ativo e 100% baixado) · cancelar (ativo/suspenso).
- Contrato com baixas não pode ser removido (deve ser cancelado); cliente com contratos não pode ser removido.
- Fluxo de caixa projetado considera apenas contratos **ativos**, por mês de vencimento, com previsto, recebido, a vencer, vencido e saldo acumulado.

Detalhes e rastreabilidade com a modelagem: [`docs/RASTREABILIDADE.md`](docs/RASTREABILIDADE.md).
>>>>>>> ed63940 (first commit)
