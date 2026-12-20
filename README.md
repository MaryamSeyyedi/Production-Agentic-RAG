# Research Assistant

Implementation of a reasearch assistant syatem that automatically fetches academic papers, understands their context and answers the reasearch questions using advanced RAG techniques:<br/>
    
* Hybrid Retrieval Augmented Generation (with RRF)
* Automated data pipeline
* Telegram bot for mobile access
* Production Monitoring
* Memory to save metadata
* Rate limit and retry logic
* Guardrail implementation
* Observability
    
## Technology Stack

| Component  | Technology |
| ------------- | ------------- |
| Backend  | Python  |
| REST API  | FastAPI  |
| Embeddings  | Jina Embeddings  |
| PDF Parser  | Docling  |
| Search Engine  | Open Search  |
| LLM  | Ollama  |
| Caching  | Redis  |
| Workflow Orchestration  | Apache Airflow  |
| Agent Orchestration  | LangGraph  |
| Tracing  | Langfuse  |
| Database  | PostgreSQL  |
| Chat Bot  | Telegram Bot  |
| UI  | Gradio  |


## Project Overview

![Project Overview](image-1.png)

## Setup

### Prerequisites
- Docker and Docker Compose
- Jina API Key
- Langfuse Public/Secret Key
- Redis Password
- Telegram Bot Token


### Installation

Create Conda environment, install requirements:
```
python -m venv .venv
source .venv\Scripts\activate
pip install -r requirements.txt
```

### Start Services

Start services using Docker Compose:

```
docker compose up --build -d
curl http://localhost:8000/api/v1/health
```

| Service  | Port | Dashboard |
| ------------- | ------------- | ------------- |
| Gradio Chat Interface   | 7861  | [http://localhost:7861](http://localhost:7861)
| OpenSearch Dashboard   | 5601  | [http://localhost:5601](http://localhost:5601)
| Airflow Dashboard   | 8080  | [http://localhost:8080](http://localhost:8080)
| Langfuse Dashboard   | 3000  | [http://localhost:3000](http://localhost:3000)


### API Endpoints

| Endpoint  | Method | Description |
| ------------- | ------------- | ------------- |
| /health   | GET  | Service health check
| /api/v1/papers   | GET  | List stored papers
| /health   | GET  | Get specific paper
| /health   | POST  | BM25 keyword search
| /health   | POST  | Hybrid search (BM25 + Vector)	


### Available Commands

| Command | Description |
|---------|-------------|
| `make start` | Start all services |
| `make stop` | Stop all services |
| `make restart` | Restart all services |
| `make status` | Show service status |
| `make logs` | Show service logs |
| `make health` | Check all services health |
| `make setup` | Install Python dependencies |
| `make format` | Format code |
| `make lint` | Lint and type check |
| `make test` | Run tests |
| `make test-cov` | Run tests with coverage |
| `make clean` | Clean up everything |

