# Município Aberto — estudo de caso

## Problema e proposta

Relatórios fiscais públicos possuem códigos, etapas e classificações que dificultam uma primeira leitura. Município Aberto transforma funções de despesa da DCA em uma comparação por cidade e exercício, com acesso à fonte e indicação explícita de dados ausentes.

O projeto serve como demonstração de integração full stack: consumo de APIs públicas, persistência transacional, transformação de dados e visualização. Não apresenta métricas de usuários, impacto social ou desempenho em escala porque essas medições ainda não foram realizadas.

## Roteiro de demonstração

1. Execute o projeto conforme o [README](../README.md) e abra `http://localhost:8088`.
2. Comece em Promissão/SP, exercício 2025. Observe Saúde, Educação e Infraestrutura.
3. Compare 2022–2026 e alterne para valores por habitante. Explique que anos sem relatório continuam sem valores.
4. Troque a etapa da despesa e exporte o CSV. O arquivo inclui os cinco exercícios carregados.
5. Abra “Fontes e metodologia” para explicar as classificações e “Sobre o projeto” para mostrar a arquitetura e acessar as fontes.
6. Em `/docs`, experimente `GET /api/despesas/3541604?ano=2025`. Compare `coletado`, `disponivel` e `funcoes` com a interface.

## Arquitetura

```mermaid
flowchart LR
    UI[React e Recharts] --> API[FastAPI]
    API --> DB[(PostgreSQL / SQLite)]
    API --> IBGE[IBGE: catálogo municipal]
    API --> STN[SICONFI: DCA I-E]
    CLI[Pipeline manual] --> API
```

O navegador usa a API própria; a coleta externa acontece no backend. O SICONFI é paginado, e a resposta original fica em `snapshots`. Apenas as funções de dois dígitos com `cod_conta=TotalDespesas` alimentam `despesas`. A substituição das duas tabelas ocorre na mesma transação. O cache é por município e ano; selecionar outra etapa não exige outra coleta.

## APIs e como chegar aos dados

| Fonte | Papel | Entrada |
| --- | --- | --- |
| [SICONFI / Tesouro Nacional](https://apidatalake.tesouro.gov.br/docs/siconfi/) | Despesas anuais declaradas pelos entes | Endpoint `/dca`, parâmetros `an_exercicio`, `id_ente`, `no_anexo` e `offset` |
| [IBGE / Localidades](https://servicodados.ibge.gov.br/api/docs/localidades) | Nome, código e UF dos municípios | `/api/v1/localidades/municipios?orderBy=nome` |
| [API do projeto](api/README.md) | Validação, cache e resposta para a interface | `/api/municipios`, `/api/despesas/{codigo}` e `/api/health` |

Para reproduzir uma consulta externa:

```bash
curl "https://apidatalake.tesouro.gov.br/ords/cdwhprd/siconfi/tt/dca?an_exercicio=2025&id_ente=3541604&no_anexo=DCA-Anexo%20I-E&offset=0"
```

O retorno é paginado: continue por `offset` enquanto `hasMore` for verdadeiro. O backend já faz isso. A [documentação do Tesouro](https://apidatalake.tesouro.gov.br/docs/siconfi/) orienta no máximo uma requisição por segundo; o coletor serializa requisições no processo e aguarda 1,1 s. Não execute vários coletores simultaneamente.

## Decisões e compromissos

- **Cache persistente:** reduz consultas externas e preserva a origem. Em contrapartida, exige `--refresh` para retificações e snapshots vazios.
- **Ausência explícita:** evita apresentar zero quando uma função não foi informada. Grupos incompletos ficam sem total.
- **Etapas separadas:** evita dupla contagem entre compromisso, liquidação e pagamento.
- **PostgreSQL em produção e SQLite local:** permite iniciar o desenvolvimento sem provisionar um servidor de banco.
- **Docker com build em etapas:** entrega frontend e API no mesmo serviço; o banco tem volume próprio.
- **Janela fixa de cinco anos:** mantém o escopo atual claro, mas requer revisão em 2027.

## Limitações atuais e evolução

Não há correção monetária, atualização agendada ou medição de qualidade dos serviços. O catálogo nacional não significa cobertura completa dos relatórios. A população usada vem do SICONFI. O frontend solicita os cinco anos em conjunto; uma falha pode interromper a exibição desse conjunto. Os locks são locais ao processo, sem coordenação distribuída.

Próximos passos possíveis, ainda não implementados: testes automatizados de integração, atualização com prazo de validade do cache, carga parcial por exercício e comparação corrigida pela inflação. A escolha deve partir de uma necessidade observada, não de aumentar a lista de tecnologias.

## Como avaliar o projeto

O build Docker e consultas reais foram verificados no desenvolvimento. Não há uma suíte automatizada ou benchmark de carga que sustente alegações de escala. Para revisar a implementação, use o [guia do código](CODIGO.md), o [contrato HTTP](api/README.md) e o histórico de commits. O repositório público não equivale a uma demonstração hospedada: execute localmente para explorar a interface.
