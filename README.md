# Município Aberto
Dashboard React + Python/FastAPI + PostgreSQL para despesas públicas municipais, de 2022 a 2026. Catálogo nacional IBGE e relatórios reais SICONFI DCA I-E, carregados sob demanda. Não utiliza números simulados.

Documentação: [API HTTP](docs/api/README.md) · [guia do código](docs/CODIGO.md).

## Executar na VPS ou computador
1. Copie `.env.example` para `.env` e configure uma senha alfanumérica longa.
2. Execute `docker compose up -d --build`.
3. Abra http://localhost:8088 (na VPS, publique com Caddy).

Exemplo Caddy, quando o proxy roda diretamente no host:
```
municipios.seudominio.com.br {
    reverse_proxy 127.0.0.1:8088
}
```
Se Caddy estiver em container, use uma rede Docker compartilhada e o nome do serviço, sem expor o banco. Ajuste o domínio e DNS antes de publicar. A configuração não altera o blog.

## Pipeline
Carga de um município: `docker compose exec app python backend/pipeline.py --municipio 3541604`
Carga nacional: `docker compose exec app python backend/pipeline.py --all`
Atualização: acrescente `--refresh`. Execute somente um processo de coleta por vez para respeitar o limite compartilhado da API. A carga nacional faz mais de dez mil consultas e pode levar muitas horas. Retomar sem --refresh reutiliza o que já foi carregado. Erros são registrados e o processo termina com falha se houver municípios pendentes.

## Desenvolvimento local
`pip install -r backend/requirements.txt`
`cd frontend && npm install && npm run build && cd ..`
`uvicorn backend.app:app --port 8000`
Sem DATABASE_URL, utiliza SQLite para facilitar a execução local. Produção via Compose usa PostgreSQL. API documentada em `/docs`. O frontend Vite também pode rodar com `npm run dev` e proxy local para a API.

## Fontes e metodologia
- https://apidatalake.tesouro.gov.br/docs/siconfi/
- https://servicodados.ibge.gov.br/api/docs/localidades
SICONFI: an_exercicio de 2022 a 2026, id_ente=código IBGE, no_anexo=DCA-Anexo I-E. Paginação por offset. Uma requisição por vez, intervalo mínimo de 1,1s e retentativas.
São preservadas as respostas brutas em snapshots e as funções em despesas. Carga transacional e idempotente por município/ano. Infraestrutura é um agrupamento analítico de 15,16,17,26. Saúde=10; Educação=12. Não soma funções com subfunções; usa cod_conta=TotalDespesas, sem operações intraorçamentárias. Função ausente gera valor não informado no grupo, sem imputação de zero. Valores nominais, sem ajuste inflacionário; etapas não se somam. O padrão é despesa liquidada. Por habitante usa população declarada pelo SICONFI no relatório, não uma série populacional anual independente. Não mede qualidade do serviço.
Todos os municípios podem ser selecionados; cobertura dos relatórios depende da entrega ao Tesouro. O cache só se atualiza ao executar pipeline --refresh; inclua isso no cron quando desejar revisar os cinco anos. Não há previsão de atualização automática ativada.

## SQL para análise
```sql
SELECT municipio, ano, SUM(valor) AS saude_liquidada
FROM despesas WHERE funcao='10' AND etapa='Despesas Liquidadas'
GROUP BY municipio,ano ORDER BY saude_liquidada DESC;
```
Frontend: filtros, troca de etapa, cartões por área, comparação entre anos, detalhamento por função, exportação CSV e metodologia. Estados de erro e ausência explícitos. Sem autenticação, pois os dados são públicos. Nenhum endpoint público permite carga nacional ou alterações administrativas.
