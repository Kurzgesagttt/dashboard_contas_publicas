# Guia do código

Este documento descreve os arquivos de implementação e o caminho dos dados. O contrato HTTP está em [docs/api/README.md](api/README.md). Os arquivos gerados (`frontend/dist`, `frontend/package-lock.json`, `backend/__pycache__` e `data/cache.db`) são saídas de build, dependências ou cache, não módulos escritos à mão.

## Caminho de uma consulta

1. `frontend/src/main.jsx` carrega o catálogo em `/api/municipios` e solicita os exercícios de 2022 a 2026 em `/api/despesas/{codigo}` para a etapa escolhida.
2. `backend/app.py` valida o município, o ano e a etapa. `ingest` serializa as coletas para não fazer duas cargas simultâneas no processo.
3. `_ingest` lê `snapshots`. Se já houver entrada e não for solicitado `refresh`, reutiliza a resposta salva. Caso contrário, pagina o relatório DCA I-E do SICONFI.
4. Na mesma transação, a aplicação substitui o snapshot e as linhas de `despesas` daquele município/ano. A rota consulta a etapa pedida e devolve as funções em JSON.
5. O frontend calcula cartões e gráfico a partir dessas funções. Se faltar uma função necessária para um grupo, mostra “Não informado” em vez de zero.

## Backend

### `backend/app.py`

É a aplicação FastAPI e o módulo de coleta. Na importação, escolhe PostgreSQL quando `DATABASE_URL` está definido; caso contrário, usa `data/cache.db` em SQLite. Cria duas tabelas se ainda não existirem:

| Tabela | Conteúdo | Chave |
| --- | --- | --- |
| `snapshots` | Resposta bruta da fonte (`payload`) e instante UTC (`coletado`). | Município e ano. |
| `despesas` | Função, nome, etapa, valor e população extraídos da resposta. | Município, ano, função e etapa. |

| Elemento | Responsabilidade |
| --- | --- |
| `request(url, params)` | Faz GET com timeout de 90 s, uma requisição por vez e intervalo mínimo de 1,1 s. Repete até quatro vezes em falhas HTTP, JSON inválido e status 429/5xx selecionados; expõe `502` após esgotar as tentativas. |
| `ingest(code, year, refresh)` | Protege a coleta com um lock do processo e chama `_ingest`. |
| `_ingest(code, year, refresh)` | Reutiliza ou busca todas as páginas da DCA I-E. Substitui snapshot e despesas do município/ano em uma transação; seleciona apenas contas no formato `NN - Nome` com `cod_conta=TotalDespesas`. Retorna linhas brutas e instante de coleta. |
| `municipios()` | Lê `data/municipios.json` ou busca o catálogo do IBGE, extrai código, nome e UF e salva o arquivo. Atende `GET /api/municipios`. |
| `despesas(codigo, ano, etapa)` | Valida parâmetros, aciona a coleta, consulta `despesas` e converte `valor` de `Decimal` para número JSON. Atende `GET /api/despesas/{codigo}`. |
| `health()` | Verifica o banco com `SELECT 1`; atende `GET /api/health`. |
| `home()` | Entrega `frontend/dist/index.html` se o build existir; `/assets` é servido por `StaticFiles`. |

O lock é local ao processo Python. O Compose inicia um único processo Uvicorn. Os dados públicos são lidos de URLs fixas; as consultas SQL usam parâmetros nomeados. O endpoint de despesas não executa `refresh`: o cache é atualizado pelo pipeline.

### `backend/pipeline.py`

Script de carga manual. `--municipio` escolhe um código IBGE (padrão `3541604`); `--all` percorre todo o catálogo; `--refresh` força nova busca mesmo com snapshot em cache. Para cada município, processa de 2022 a 2026. Registra quantidade de linhas brutas por ano, acumula falhas e termina com erro quando alguma coleta falha. Executa sequencialmente; uma carga nacional pode demorar muitas horas.

Exemplo:

```bash
docker compose exec app python backend/pipeline.py --municipio 3541604 --refresh
```

### `backend/requirements.txt`

Lista as bibliotecas do servidor: FastAPI e Uvicorn para HTTP, HTTPX para fontes externas, SQLAlchemy para acesso ao banco e Psycopg para PostgreSQL. Em execução local sem `DATABASE_URL`, SQLAlchemy usa SQLite da biblioteca padrão.

## Frontend

### `frontend/src/About.jsx`

Componente da aba “Sobre o projeto”. Apresenta o objetivo, roteiro de uso, fontes oficiais, fluxo dos dados, decisões e limitações. Seus links levam à documentação externa, exemplos JSON, estudo de caso e Swagger local. Não depende da disponibilidade dos relatórios para renderizar o conteúdo.

### `frontend/src/main.jsx`

Contém a interface React inteira e monta `App` em `#root`.

| Elemento | Responsabilidade |
| --- | --- |
| `money(n)` | Formata moeda em `pt-BR` sem casas decimais; `null` ou `undefined` vira “Não informado”. |
| `groups` | Define Saúde (10), Educação (12) e Infraestrutura (15, 16, 17, 26), além de ícone e cor. |
| `get(u)` | Busca JSON da API e transforma respostas HTTP de erro em exceção para a interface. |
| Estado de `App` | Guarda catálogo, município (`3541604` por padrão), ano (`2025`), etapa, modo por habitante, dados, carregamento, erro e aba aberta. |
| Primeiro `useEffect` | Carrega o catálogo ao montar a página. |
| Segundo `useEffect` | Recarrega os cinco exercícios quando município ou etapa mudam; ignora respostas antigas após desmontagem ou nova consulta. |
| `value(g, y)` | Soma as funções exigidas pelo grupo. Retorna `null` quando faltam dados; no modo por habitante divide pela população positiva informada pela primeira função. |
| `chart` | Prepara as três categorias com valores dos cinco exercícios para o Recharts. |
| `download()` | Gera CSV dos dados carregados no navegador, com cabeçalho e BOM UTF-8. |

O JSX exibe menu e metodologia, filtros, cartões, gráfico, tabela por função, coleta e estados de carregamento/erro/ausência. A tabela usa as funções 10, 12, 15, 16, 17 e 26. O botão CSV depende de dados disponíveis no ano selecionado, mas exporta as linhas dos cinco anos carregados. O frontend não altera dados no servidor.

### `frontend/src/style.css`

Define tipografia, cores, layout lateral, filtros, cartões, gráfico, tabela e avisos. As regras `@media` adaptam a página abaixo de 950 px e reorganizam o menu e os cartões abaixo de 650 px. A fonte DM Sans é carregada do Google Fonts, com fallback para fontes do sistema.

### `frontend/index.html`, `frontend/vite.config.js` e `frontend/package.json`

`index.html` define idioma `pt-BR`, título, elemento `#root` e entrada `src/main.jsx`. `vite.config.js` encaminha `/api` para `http://localhost:8000` durante o desenvolvimento. `package.json` define scripts `build` e `dev` e as dependências React, Recharts, Lucide e Vite.

## Container e dados

| Arquivo | Responsabilidade |
| --- | --- |
| `Dockerfile` | Compila o frontend em Node 22 e copia `dist` para a imagem Python 3.12, instala as dependências e inicia Uvicorn na porta 8000. |
| `compose.yaml` | Sobe PostgreSQL 16 e o serviço `app`, espera o banco ficar saudável, passa `DATABASE_URL`, expõe a aplicação apenas em `127.0.0.1:${APP_PORT:-8088}` e mantém volumes `postgres` e `cache`. |
| `.env.example` | Modelo de `POSTGRES_PASSWORD` e `APP_PORT` para o Compose. Copie para `.env` e substitua a senha antes de subir os serviços. |
| `.env` | Configuração local usada pelo Compose; pode conter credenciais e não deve ser publicada. |
| `.dockerignore` | Exclui `.env`, dependências locais, `data` e `.git` do contexto de build. |
| `.gitignore` | Exclui segredos locais, caches, dependências, build do frontend e dados locais do versionamento; preserva `data/.gitkeep`. |
| `data/municipios.json` | Catálogo local do IBGE, usado para popular a seleção e validar códigos. Sem o arquivo, a API tenta gerá-lo na primeira consulta. |
| `data/.gitkeep` | Mantém o diretório `data` presente no repositório mesmo sem catálogo ou cache. |
| `README.md` | Instruções de execução, pipeline e metodologia. |

O volume `postgres` guarda as tabelas em produção. O volume `cache` cobre `/app/data`; ele guarda o catálogo quando necessário. Sem `DATABASE_URL`, o SQLite usa `data/cache.db` no diretório de trabalho local. Não há migrações: as tabelas são criadas na importação do backend.

## Limites que afetam a leitura dos dados

- Os exercícios aceitos vão de 2022 a 2026. Um ano aceito pode ainda não ter relatório publicado para um município.
- A janela de cinco exercícios é fixa no código e precisa avançar em 2027.
- Um snapshot vazio também fica em cache. Para verificar novamente se surgiram dados, rode o pipeline com `--refresh`.
- A API não separa “relatório ausente” de “sem funções para esta etapa”; ambos retornam `disponivel: false`.
- Valores são nominais e as etapas não devem ser somadas. O grupo Infraestrutura é uma seleção deste projeto, não uma classificação oficial única.
