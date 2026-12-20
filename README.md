# Research Assistant

Implementation of a reasearch assistant syatem that automatically fetches academic papers, understands their context and answers the reasearch questions using advanced RAG techniques:<br/>
    
* Hybrid Retrieval Augmented Generation (with RRF)
* Automated data pipeline
* Telegram bot for mobile access
* Production Monitoring
* Memory to save metadata
* Rate limit and retry logic
* Guardrail implementation
    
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


## Metrics

| Metric  | Description |
| ------------- | ------------- |
| rag_request_count_total  | total number of processed queries  |
| rag_active_sessions  | Number of active chat sessions  |
| rag_response_time_seconds  | Response time per request (Histogram)  |
| rag_user_feedback_total  | Number of Positive/Negative feedbacks  |


## Setup

### Prerequisites
- Docker and Docker Compose
- Jina API Key
- Langfuse Public/Secret Key
- Redis Password
- Telegram Bot Token


### Installation

Create Conda environment, install requirements, formet code:
```

```

### Start Services

Start services using Docker Compose:

```
docker-compose up
```

| Service  | Port | Dashboard |
| ------------- | ------------- | ------------- |
| Chat Interface   | 7861  | [http://localhost:7861](http://localhost:7861)
| OpenSearch Dashboard   | 5601  | [http://localhost:5601](http://localhost:5601)
| Airflow Dashboard   | 8080  | [http://localhost:8080](http://localhost:8080)
| Langfuse Dashboard   | 3000  | [http://localhost:3000](http://localhost:3000)


![Project Overview](image-1.png)


### Run App

Run Streamlit app:

```
streamlit run main.py --server.address=0.0.0.0
```
 Now, you can access your app using: [http://localhost:8501](http://localhost:8501) 




### Workflow

