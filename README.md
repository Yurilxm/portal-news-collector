# Raspador Inteligente de Notícias

Sistema para coletar notícias de portais brasileiros de forma automatizada. O backend detecta padrões HTML de cada portal, extrai links de matérias, filtra por janela de tempo e salva o conteúdo em SQLite e arquivos Markdown. A interface web permite cadastrar portais, disparar coletas e acompanhar o progresso em tempo real.

## Arquitetura

```
┌─────────────────┐     HTTP REST      ┌──────────────────────────────────┐
│  Frontend       │ ◄────────────────► │  Backend FastAPI (porta 8000)    │
│  HTML/CSS/JS    │                    │                                  │
│  (porta 8080)   │                    │  routers/  →  API REST           │
└─────────────────┘                    │  jobs.py   →  tarefas async      │
                                       │  news_scraper/ → motor de scrape │
                                       └──────────┬───────────────────────┘
                                                  │
                                    ┌─────────────┴─────────────┐
                                    ▼                           ▼
                             scraper.db                   backend/data/
                           (SQLite)                      (*.md por portal)
```

### Fluxo de coleta

1. **Cadastro** — o usuário informa nome, URL da listagem e dias retroativos do portal.
2. **Detecção de máscara** — heurísticas analisam o HTML e derivam seletores CSS para links, título, data e autor.
3. **Descoberta de links** — a listagem é carregada (HTTP ou Playwright para paginação dinâmica).
4. **Extração** — cada matéria é baixada e processada com trafilatura + seletores detectados.
5. **Resumo IA** *(opcional)* — se Ollama estiver habilitado, gera um resumo em português via `llama3.1:8b`.
6. **Persistência** — notícias novas são gravadas no banco e em arquivos `.md` com front-matter YAML.

## Requisitos

- Python 3.11 ou superior
- Chromium (instalado via Playwright)
- Ollama *(opcional)* — para resumo automático de notícias

## Instalação

### Instalação automática (recomendado)

**Windows (PowerShell):**

```powershell
.\install.ps1
```

**Linux/macOS:**

```bash
chmod +x install.sh start.sh
./install.sh
```

O script faz tudo automaticamente:
- Verifica Python 3.11+
- Cria o ambiente virtual (`.venv`)
- Instala dependências e Chromium (Playwright)
- Copia `.env.example` → `.env` (se ainda não existir)
- Testa conexão com o Ollama

### Instalação manual

```bash
# 1. Clonar ou acessar o projeto
cd raspagem_portais

# 2. Criar ambiente virtual (recomendado)
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

# 3. Instalar dependências do backend
pip install -r backend/requirements.txt

# 4. Instalar o navegador Chromium para sites com paginação dinâmica
python -m playwright install chromium

# 5. Configurar variáveis de ambiente
cp .env.example .env
# Edite .env com a URL do Ollama e demais configs
```

## Execução

### Com scripts (recomendado)

**Windows:**

```powershell
.\start.ps1 backend    # terminal 1
.\start.ps1 frontend   # terminal 2
```

**Linux/macOS:**

```bash
./start.sh backend     # terminal 1
./start.sh frontend    # terminal 2
```

### Manual

Abra dois terminais:

**Terminal 1 — API (backend):**

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Interface (frontend):**

```bash
cd frontend
python -m http.server 8080
```

Acesse `http://localhost:8080` no navegador. A API fica em `http://localhost:8000` e a documentação interativa (Swagger) em `http://localhost:8000/docs`.

## Estrutura do projeto

```
raspagem_portais/
├── backend/
│   ├── app/
│   │   ├── main.py              # Entry point FastAPI
│   │   ├── config.py            # Caminhos (DB, data/)
│   │   ├── jobs.py              # Gerenciador de jobs em memória
│   │   ├── schemas.py           # Modelos Pydantic da API
│   │   ├── routers/             # Endpoints REST
│   │   │   ├── portais.py
│   │   │   ├── noticias.py
│   │   │   ├── status.py
│   │   │   ├── jobs.py
│   │   │   └── ollama.py
│   │   └── news_scraper/        # Motor de scraping
│   │       ├── pipeline.py      # Orquestração da coleta
│   │       ├── ollama_client.py # Cliente Ollama (resumo IA)
│   │       ├── mask.py          # Detecção de seletores CSS
│   │       ├── link_discovery.py
│   │       ├── extractor.py
│   │       ├── fetcher.py
│   │       ├── browser.py       # Playwright (carregar mais)
│   │       ├── db.py            # SQLite
│   │       ├── storage.py       # Gravação em Markdown
│   │       └── utils.py
│   ├── data/                    # Notícias coletadas (.md) — gerado em runtime
│   ├── scraper.db               # Banco SQLite — gerado em runtime
│   └── requirements.txt
├── .env.example                 # Template de configuração
├── .env                         # Config local (não commitar)
└── frontend/
    ├── index.html
    ├── app.js
    └── style.css
```

## API — endpoints principais

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/health` | Health check (inclui status do Ollama) |
| GET | `/api/ollama/status` | Diagnóstico completo do Ollama |
| POST | `/api/noticias/{id}/resumir` | Gerar/regenerar resumo IA de uma notícia |
| GET/POST/PUT/DELETE | `/api/portais` | CRUD de portais |
| POST | `/api/portais/{id}/detectar` | Job: detectar padrão HTML |
| POST | `/api/portais/{id}/coletar` | Job: coletar notícias |
| POST | `/api/portais/detectar-todos` | Job: detectar em lote |
| POST | `/api/portais/coletar-todos` | Job: coletar em lote |
| GET | `/api/noticias` | Listagem paginada (filtros por portal e data) |
| DELETE | `/api/noticias` | Apagar notícias (e arquivos `.md`) |
| GET | `/api/status` | Resumo agregado por portal |
| GET | `/api/jobs/{id}` | Status e logs de um job |
| POST | `/api/jobs/{id}/cancelar` | Cancelamento cooperativo |

### Jobs assíncronos

Operações longas (detectar padrão, coletar notícias) rodam em background. O fluxo típico:

1. `POST /api/portais/{id}/coletar` → retorna `{ "job_id": "..." }`
2. `GET /api/jobs/{job_id}` → consultar status, progresso e logs
3. `POST /api/jobs/{job_id}/cancelar` → interromper no próximo checkpoint

Jobs ficam em memória e são perdidos ao reiniciar o servidor.

### Parâmetros úteis na coleta

- `horas` — sobrepõe a janela retroativa do portal (ex.: `?horas=24` para últimas 24h)
- `pular_redeteccao` — usa a máscara já salva sem tentar redetectar

## Formato dos arquivos coletados

Cada notícia é salva em:

```
backend/data/{portal-slug}/{YYYY-MM-DD|sem-data}/{titulo-slugificado}.md
```

Exemplo de front-matter:

```yaml
---
titulo: "Título da matéria"
url: "https://..."
portal: "Nome do Portal"
data_publicacao: "2026-07-20"
autor: "Redação"
resumo: "Resumo gerado pelo Ollama..."
---

Conteúdo completo da notícia...
```

## Configuração (.env)

Copie `.env.example` para `.env` na raiz do projeto:

```bash
cp .env.example .env
```

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| `API_HOST` | Host do servidor FastAPI | `0.0.0.0` |
| `API_PORT` | Porta do servidor | `8000` |
| `CORS_ORIGINS` | Origens CORS (`*` ou lista separada por vírgula) | `*` |
| `DELAY_ENTRE_REQUISICOES` | Pausa entre requisições na coleta (segundos) | `1.0` |
| `OLLAMA_ENABLED` | Ativa resumo automático via IA | `false` |
| `OLLAMA_BASE_URL` | URL do servidor Ollama | `http://localhost:11434` |
| `OLLAMA_MODEL` | Modelo a usar | `llama3.1:8b` |
| `OLLAMA_TIMEOUT` | Timeout das requisições ao Ollama (segundos) | `120` |
| `OLLAMA_MAX_CONTENT_CHARS` | Máximo de caracteres enviados ao modelo | `6000` |

### Modelo recomendado

Entre os modelos disponíveis no servidor Ollama da InterTV, **`llama3.1:8b`** foi escolhido por oferecer o melhor equilíbrio entre qualidade de resumo em português e tempo de resposta. Alternativas:

| Modelo | Quando usar |
|--------|-------------|
| `llama3.1:8b` | **Padrão** — melhor qualidade geral |
| `mistral:latest` | Boa alternativa, um pouco mais rápido |
| `llama3:latest` | Similar ao 3.1, porém versão anterior |
| `phi3:latest` | Mais leve e rápido, qualidade inferior |

## Portais suportados

O sistema funciona com qualquer portal de notícias que tenha uma página de listagem acessível. Portais já testados incluem CNN Brasil, Estadão, Folha, O Globo, Metrópoles, R7, Terra, Poder360 e outros.

Para adicionar um portal:

1. Cadastre nome e URL da listagem na aba **Portais**
2. Clique em **Detectar padrão** para gerar os seletores CSS
3. Clique em **Coletar** para iniciar a raspagem

## Configuração adicional

| Item | Local | Valor padrão |
|------|-------|--------------|
| URL da API (frontend) | `frontend/app.js` | `http://localhost:8000/api` |
| Variáveis de ambiente | `.env` | Ver `.env.example` |

Para deploy, altere `API_BASE` em `frontend/app.js` e restrinja `CORS_ORIGINS` no `.env`.

## Limitações conhecidas

- **Sem autenticação** — a API é aberta; use apenas em ambiente local ou proteja com proxy/reverse proxy.
- **Jobs voláteis** — reiniciar o servidor cancela jobs em andamento.
- **Datas não parseadas** — matérias sem data reconhecida vão para a pasta `sem-data/`.
- **Sites dinâmicos** — alguns portais exigem Playwright; timeouts podem ocorrer em listagens pesadas.
- **Ollama opcional** — coleta funciona sem IA; resumo é ignorado se Ollama estiver offline.
- **Coleta mais lenta com IA** — cada notícia nova gera uma chamada ao modelo (~5–30s).

## Desenvolvimento

```bash
# Rodar com reload automático
cd backend && uvicorn app.main:app --reload --port 8000

# Documentação OpenAPI
open http://localhost:8000/docs
```

### Dependências principais

| Pacote | Uso |
|--------|-----|
| FastAPI + Uvicorn | API REST |
| BeautifulSoup + lxml | Parsing HTML |
| trafilatura | Extração de conteúdo |
| Playwright | Renderização JS e "carregar mais" |
| python-dotenv | Carregamento do `.env` |
| Ollama (via HTTP) | Resumo automático de notícias |
| dateparser | Parsing de datas em pt-BR |
| python-slugify | Nomes de arquivo e pastas |

## Licença

Projeto de uso interno/educacional. Respeite os termos de uso dos portais ao coletar conteúdo.
