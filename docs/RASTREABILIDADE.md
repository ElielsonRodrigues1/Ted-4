# Rastreabilidade: requisitos → modelagem UML → código → testes

> **Atenção (conferir antes de entregar):** o Diagrama de Classes e a numeração dos requisitos
> abaixo foram **reconstruídos a partir do domínio do projeto** (contratos da Bazzan, situação
> financeira × administrativa, fluxo de caixa projetado). Os IDs `RF`/`RNF` são provisórios.
> Substitua-os pelos da TED 03 e registre na seção 6 qualquer diferença entre o diagrama oficial
> e o código.

## 1. Diagrama de Classes (implementado)

```mermaid
classDiagram
    class Cliente {
        <<abstract>>
        +nome: str
        +documento: str
        +email: str
        +rotulo_documento()* str
        +documento_formatado()* str
        +to_dict() dict
        +from_dict(dados)$ Cliente
    }
    class ClientePF
    class ClientePJ
    class Contrato {
        +codigo: str
        +descricao: str
        +valor_total: Decimal
        +data_inicio: date
        +situacao: SituacaoAdministrativa
        +valor_pago: Decimal
        +saldo: Decimal
        +gerar_parcelas(qtd, primeiro_vencimento)
        +baixar_parcela(numero, valor, data)
        +situacao_financeira(hoje) SituacaoFinanceira
        +suspender() / reativar() / encerrar() / cancelar()
    }
    class Parcela {
        +numero: int
        +valor: Decimal
        +vencimento: date
        +valor_pago: Decimal
        +saldo: Decimal
        +situacao(hoje) SituacaoFinanceira
        +baixar(valor, data)
    }
    class FluxoCaixaProjetado {
        +projetar(hoje) list~LinhaFluxo~
    }
    class ContratoService
    class Repositorio {
        <<abstract>>
        +adicionar() obter() listar() atualizar() remover() existe()
    }
    class RepositorioJSON
    class RepositorioClientes
    class RepositorioContratos

    Cliente <|-- ClientePF
    Cliente <|-- ClientePJ
    Contrato "*" --> "1" Cliente : associação
    Contrato "1" *-- "1..*" Parcela : composição
    FluxoCaixaProjetado o-- "*" Contrato : agregação
    Repositorio <|-- RepositorioJSON
    RepositorioJSON <|-- RepositorioClientes
    RepositorioJSON <|-- RepositorioContratos
    RepositorioContratos --> RepositorioClientes : resolve cliente
    ContratoService --> Repositorio
    ContratoService ..> FluxoCaixaProjetado
```

## 2. Requisitos → código → testes

| ID | Requisito | Implementação | Testes |
|----|-----------|---------------|--------|
| RF01 | Cadastrar, listar e remover clientes (PF com CPF, PJ com CNPJ) | `models/cliente.py`, `ContratoService.cadastrar_cliente/remover_cliente` | `TestCliente`, `test_cliente_com_contrato_nao_pode_ser_removido` |
| RF02 | Cadastrar contrato vinculado a um cliente, com valor, início e parcelas | `Contrato`, `ContratoService.cadastrar_contrato` | `TestContrato`, `test_cadastrar_contrato_gera_parcelas_e_persiste` |
| RF03 | Gerar parcelas mensais cuja soma é o valor total | `Contrato.gerar_parcelas` | `test_gera_parcelas_e_resto_vai_para_a_ultima`, `test_vencimentos_mensais_respeitam_fim_de_mes` |
| RF04 | Baixar parcela total ou parcialmente | `Parcela.baixar`, `Contrato.baixar_parcela`, `ContratoService.baixar_parcela` | `TestParcela`, `test_baixar_parcela_persiste_e_muda_situacao` |
| RF05 | Calcular situação financeira (baixado, baixado parcialmente, vencido, a vencer) | `Parcela.situacao`, `Contrato.situacao_financeira` | `test_situacoes`, `test_situacao_financeira_do_contrato` |
| RF06 | Manter situação administrativa separada da financeira | `SituacaoAdministrativa`, `Contrato.suspender/reativar/encerrar/cancelar` | `test_situacao_administrativa_independe_da_financeira`, `test_transicoes_invalidas` |
| RF07 | Listar contratos filtrando por situação financeira | `ContratoService.listar_contratos` | `test_filtro_por_situacao_financeira` |
| RF08 | Projetar fluxo de caixa por mês | `services/fluxo_caixa.py` | `TestFluxoCaixa` |
| RF09 | Persistir dados e recuperá-los após reiniciar | `persistence/` | `test_dados_permanecem_apos_reabrir`, `test_crud_de_clientes` |
| RNF01 | Integridade dos dados (backup prévio, gravação atômica) | `persistence/arquivos.py` | `test_alteracao_gera_backup_com_conteudo_original`, `test_falha_no_backup_cancela_gravacao`, `test_falha_na_substituicao_nao_corrompe_original_nem_deixa_temporario` |
| RNF02 | Mensagens de erro claras, sem encerrar a aplicação | `traduzir_erros`, `cli.main` | `test_arquivo_inexistente`, `test_json_invalido_informa_linha_e_coluna`, `test_codificacao_invalida`, `test_permissao_negada` |
| RNF03 | Precisão monetária | `util.para_decimal` (`Decimal`) | `test_dinheiro_usa_decimal_sem_erro_de_ponto_flutuante` |
| RNF04 | Sem dependências externas / portável | somente biblioteca padrão | — |

## 3. Relacionamentos UML → código

| UML | Onde | Como aparece no código |
|-----|------|------------------------|
| Herança | `ClientePF`, `ClientePJ` → `Cliente`; `RepositorioClientes`, `RepositorioContratos` → `RepositorioJSON` → `Repositorio` | `class ClientePF(Cliente)` |
| Associação | `Contrato` → `Cliente` | atributo `contrato.cliente`; no JSON, só o documento (referência) |
| Composição | `Contrato` ◆ `Parcela` | parcelas criadas e guardadas só pelo contrato; `parcelas` devolve tupla imutável; gravadas dentro do contrato |
| Agregação | `FluxoCaixaProjetado` ◇ `Contrato` | recebe contratos já existentes, sem ser dono deles |

## 4. Pilares da POO

- **Encapsulamento:** atributos privados com `@property` e validação nos setters (`Cliente.nome/documento/email`, `Contrato.codigo/cliente/descricao`); `Parcela` e `Contrato` só mudam valores por métodos de negócio (`baixar`, `baixar_parcela`).
- **Herança:** `ClientePF`/`ClientePJ` reutilizam validação de nome/e-mail e serialização de `Cliente`; repositórios concretos reutilizam o CRUD de `RepositorioJSON`.
- **Polimorfismo:** `rotulo_documento`, `_documento_valido` e `documento_formatado` mudam conforme o cliente; `Cliente.from_dict` devolve a subclasse certa; `ContratoService` depende de `Repositorio`, não de JSON.
- **Abstração:** `Cliente` e `Repositorio` são classes abstratas (`ABC`, `@abstractmethod`) que definem contratos de comportamento.

## 5. Métodos especiais

| Método | Classe | Utilidade |
|--------|--------|-----------|
| `__str__` | `Cliente`, `Parcela`, `Contrato` | texto exibido no menu (ex.: `Contrato CT-001 - ... R$ 12.000,00 em 6x [ativo]`) |
| `__repr__` | `Cliente`, `Parcela`, `Contrato` | inspeção/depuração |
| `__eq__` / `__hash__` | `Cliente` (tipo + documento), `Contrato` (código) | identidade de negócio; usado para saber se um cliente tem contratos |
| `__len__` | `Contrato`, `RepositorioJSON` | nº de parcelas; nº de registros |
| `__bool__` | `Contrato` | evita que contrato sem parcelas seja "falso" por causa do `__len__` |

## 6. Registro de alterações e decisões em relação à especificação

| Nº | Decisão | Justificativa |
|----|---------|---------------|
| 1 | Valores monetários em `Decimal`, gravados como texto no JSON | `float` acumula erro (0,1 + 0,2 ≠ 0,3) e quebraria o fechamento das parcelas |
| 2 | Situação financeira **calculada**, não gravada | depende da data atual; gravar deixaria o dado desatualizado |
| 3 | Parcela vencida com pagamento parcial é "vencido" | o saldo restante está em atraso; "baixado parcialmente" vale para parcelas ainda no prazo |
| 4 | Prioridade no contrato: baixado > vencido > baixado parcialmente > a vencer | inadimplência deve aparecer mesmo que outras parcelas tenham sido pagas |
| 5 | Fluxo de caixa só com contratos ativos | suspensos/cancelados/encerrados não geram recebimentos futuros |
| 6 | Persistência em JSON (não banco) | volume pequeno, sem dependências; `Repositorio` abstrato permite trocar por SQLite sem mexer nos serviços |
| 7 | *(preencher)* diferenças encontradas ao comparar com o Diagrama de Classes da TED 03 | — |
