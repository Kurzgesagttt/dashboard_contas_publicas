# API HTTP

Base local com Docker Compose: `http://localhost:8088`. Em desenvolvimento com Uvicorn: `http://localhost:8000`. O frontend e a API usam a mesma origem em produção. O FastAPI também publica a especificação gerada em `/openapi.json` e a interface interativa em `/docs`.

Os endpoints são somente leitura, retornam JSON e não exigem autenticação. A primeira consulta de despesas pode demorar: ela busca e armazena o relatório do SICONFI antes de responder. A ausência de dados para um exercício não é um erro HTTP.

## `GET /api/municipios`

Retorna o catálogo de municípios do IBGE usado para validar `codigo`. Não recebe parâmetros. O catálogo é lido de `data/municipios.json`; se o arquivo não existir, é buscado na API de Localidades do IBGE e salvo nesse caminho.

Resposta `200`:

```json
[
  {"id": 3541604, "nome": "Promissão", "uf": "SP"}
]
```

| Campo | Tipo | Significado |
| --- | --- | --- |
| `id` | inteiro | Código IBGE do município. |
| `nome` | texto | Nome do município. |
| `uf` | texto | Sigla da unidade federativa. |

O exemplo mostra o formato de um item; a resposta contém o catálogo inteiro. Se a fonte oficial falhar durante a criação do catálogo, a API responde `502`.

## `GET /api/despesas/{codigo}`

Retorna as despesas por função pública, município, exercício e etapa. Exemplo:

```bash
curl "http://localhost:8088/api/despesas/3541604?ano=2025&etapa=Despesas%20Liquidadas"
```

| Parâmetro | Local | Tipo | Padrão | Regra |
| --- | --- | --- | --- | --- |
| `codigo` | caminho | inteiro | obrigatório | Deve existir no catálogo de municípios do IBGE. |
| `ano` | consulta | inteiro | `2025` | Aceita os exercícios de `2022` a `2026`. |
| `etapa` | consulta | texto | `Despesas Liquidadas` | `Despesas Liquidadas`, `Despesas Pagas` ou `Despesas Empenhadas`; o texto deve ser exato. |

Resposta `200` com funções, em formato abreviado:

```json
{
  "ano": 2025,
  "codigo": 3541604,
  "etapa": "Despesas Liquidadas",
  "coletado": "2026-12-06T12:00:00+00:00",
  "disponivel": true,
  "funcoes": [
    {"funcao": "10", "nome": "Saúde", "valor": 123456.78, "populacao": 100000}
  ],
  "fonte": "https://apidatalake.tesouro.gov.br/ords/cdwhprd/siconfi/tt/dca"
}
```

Os números e a data acima ilustram apenas o formato, não são valores observados. `funcoes` contém todas as funções encontradas para a etapa solicitada, ordenadas pelo código da função. A função é uma string de dois dígitos. `valor` é um número em reais ou `null`; `populacao` é um inteiro ou `null`, conforme a fonte. `coletado` é a data UTC em que o relatório foi buscado e armazenado, não a data do exercício.

Quando não há funções para a etapa, a resposta continua sendo `200`, com `disponivel: false` e `funcoes: []`. Isso pode significar relatório ausente ou ausência de linhas compatíveis na fonte; a API não distingue os dois casos.

| Status | Situação |
| --- | --- |
| `400` | `etapa` fora das três opções aceitas. |
| `404` | `codigo` não consta no catálogo de municípios. |
| `422` | Parâmetro de caminho ou `ano` inválido, inclusive ano fora de 2022–2026. |
| `502` | A fonte oficial falhou ou retornou resposta inválida após as tentativas. |

O SICONFI é consultado com `an_exercicio`, `id_ente`, `no_anexo=DCA-Anexo I-E` e `offset`. A aplicação percorre todas as páginas e conserva somente linhas de funções de dois dígitos com `cod_conta=TotalDespesas`. Os valores são nominais. Uma função ausente não é transformada em zero. As etapas são alternativas e não devem ser somadas.

### Cache e atualização

Cada par município/ano é armazenado em `snapshots` junto com o instante de coleta; as linhas filtradas ficam em `despesas`. Consultas seguintes reutilizam esse snapshot, inclusive quando veio vazio. A troca de etapa usa os mesmos dados já armazenados. Para buscar novamente um município/ano, execute o pipeline com `--refresh` (veja [guia do código](../CODIGO.md#pipeline)). Não há atualização automática.

## `GET /api/health`

Executa `SELECT 1` no banco. Resposta `200` quando a conexão funciona:

```json
{"status":"ok"}
```

Falhas de banco não recebem um formato próprio nessa rota; o FastAPI retorna erro de servidor.

## Rotas da interface

`GET /` entrega o HTML do frontend e `/assets/*` entrega os arquivos compilados, somente quando `frontend/dist` existe. Em desenvolvimento, o Vite serve a interface e encaminha `/api` para `localhost:8000`.
