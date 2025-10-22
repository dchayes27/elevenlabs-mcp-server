# ElevenLabs MCP Server

> FastAPI-powered implementation of the **Model-Context-Protocol (MCP)** exposing ElevenLabs Text-to-Speech as easily consumable MCP tools.

This repo lets any MCP-compatible client list voices, generate speech, and plug high-quality audio into conversational AI flows. It runs locally or in Docker, is fully environment-configurable, and ships with tests & CI-ready linting.

---

## 1. Project Overview

• Bridges ElevenLabs’ REST API to the open-source MCP ecosystem.  
• Implements `initialize`, `tools/list`, and `tools/call` methods.  
• Secure **Bearer-token** access to the `/mcp` endpoint.  
• Ships with production-ready Docker image & Compose stack.

## 2. Architecture Diagram

![Architecture](docs/architecture.png)

<details>
<summary>Mermaid Source (click)</summary>

```mermaid
flowchart TD
  subgraph Client
    A[MCP Client] -- HTTP/JSON --> B((FastAPI))
  end

  subgraph Server
    B -- "/mcp" --> C[MCP Router]
    C -- `text_to_speech` --> D[ElevenLabs SDK]
    D -- HTTPS --> E[(ElevenLabs API)]
    C -- returns --> A
  end
```
</details>

## 3. Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.10+ |
| Docker Engine | 24+ |
| Docker Compose | v2 |
| ElevenLabs Account | API key |

## 4. Quick Start

### Local one-liner
```bash
python -m venv .venv && source .venv/bin/activate \
  && pip install -r requirements.txt \
  && uvicorn src.main:app --reload --host 0.0.0.0 --port 8080
```
Visit `http://localhost:8080/docs` for the Swagger UI.

### Docker Compose
```bash
docker compose up --build
```

## 5. Configuration

Copy & edit the template:
```bash
cp config/.env.example .env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_PORT`            | 8080 | Listening port |
| `MCP_HOST`            | 0.0.0.0 | Bind address |
| `MCP_SECRET_TOKEN`    | – | Bearer token protecting `/mcp` |
| `ELEVENLABS_API_KEY`  | – | Your ElevenLabs API key |
| `ELEVENLABS_VOICE_ID` | – | Default voice when none supplied |
| `MCP_SERVER_NAME`     | dans-mcp-server | Display name in `/health` |
| `MCP_VERSION`         | 1.0.0 | Advertised semantic version |
| `LOG_LEVEL`           | INFO | Logging level (DEBUG/INFO/…) |
| `DATABASE_URL`        | *(commented)* | Enable persistence later |

## 6. Running Locally (step-by-step)
```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
export $(grep -v "^#" .env | xargs)   # load env vars
uvicorn src.main:app --reload --host "$MCP_HOST" --port "$MCP_PORT"
```
Docs available at `http://localhost:$MCP_PORT/docs`.

## 7. Docker Deployment

Build & tag:
```bash
docker build -t ghcr.io/<user>/elevenlabs-mcp:latest .
```
Push:
```bash
docker push ghcr.io/<user>/elevenlabs-mcp:latest
```
Compose scaling snippet:
```yaml
services:
  mcp:
    image: ghcr.io/<user>/elevenlabs-mcp:latest
    deploy:
      replicas: 3
      resources:
        limits:
          memory: 512m
    env_file: .env
```

## 8. Testing & Linting

```bash
# unit + integration tests
pytest -q --cov=src tests/

# static analysis + formatting
ruff check src tests
black --check src tests
```
CI should fail on coverage or formatting regressions.

## 9. API Reference (mini)

| Path | Method | Summary |
|------|--------|---------|
| `/` | GET | Welcome & helpful links |
| `/health` | GET | Liveness + ElevenLabs connectivity |
| `/mcp` | POST | MCP protocol entrypoint |

Full OpenAPI spec + interactive UI live at `/docs`.  
Additional protocol docs in [`docs/`](docs/).

## 10. Troubleshooting FAQ

| Symptom | Fix |
|---------|-----|
| `401 Unauthorized` on `/mcp` | Pass `Authorization: Bearer <MCP_SECRET_TOKEN>` |
| `503 ElevenLabs client not available` | Verify `ELEVENLABS_API_KEY` |
| Port already in use | Change `MCP_PORT` or free the port |
| Audio file not saved | Ensure `./data` exists & is writable in container |

## 11. Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for branch strategy, code style, and issue workflow.

## 12. License & Acknowledgements

Licensed under the **MIT License** – see [LICENSE](LICENSE).

Thanks to **ElevenLabs**, **FastAPI**, **Pydantic**, **Uvicorn**, and the **MCP** community for their great tools & inspiration.

