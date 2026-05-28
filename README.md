## Sentiment Agent – Complaint Management System

This service is a **production-ready Sentiment Agent** for a multi-agent complaint management system.  
It exposes an async FastAPI API backed by **Google Gemini 2.0 Flash** via **Google ADK** and applies deterministic scoring logic for urgency and priority.

### Architecture Overview

- **FastAPI layer (`app/main.py`)**: HTTP API, request/response validation, error handling.
- **Domain models (`app/models.py`)**: Pydantic models for requests, responses, and enums.
- **Scoring logic (`app/scoring.py`)**: Deterministic urgency score and priority mapping.
- **Prompting (`app/prompts.py`)**: System prompt and few-shot examples for Gemini.
- **Agent wrapper (`app/agent.py`)**: Google ADK `Agent` with Gemini 2.0 Flash.
- **Configuration (`app/config.py`)**: Environment-driven settings.
- **Utilities & logging (`app/utils.py`)**: Structured JSON logging helpers.

The agent is intended to be orchestrated by upstream triage agents and to feed downstream routing agents.

### Environment Variables

Create a `.env` file based on `.env.example`:

- **`GOOGLE_API_KEY`**: Gemini API key (required for calling Gemini 2.0 Flash).
- **`GEMINI_MODEL`**: Model name, default `gemini-2.0-flash`.
- **`AGENT_MODE`**: `auto` | `online` | `offline`.
  - `auto` (default): use Gemini when API key is present, otherwise offline fallback.
  - `online`: force Gemini-only, fail fast if API key is missing or upstream fails.
  - `offline`: never call Gemini, use local heuristic sentiment/emotion labels.
- **`ENVIRONMENT`**: `local` | `dev` | `prod`.
- **`LOG_LEVEL`**: e.g. `INFO`, `DEBUG`.
- **`REQUEST_TIMEOUT_SECONDS`**: ADK runner timeout per request.

### Setup & Installation

```bash
cd sentiment-agent
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set GOOGLE_API_KEY (optional when AGENT_MODE=offline)
```

### Running Locally

Start the API with uvicorn:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Mode examples:

```bash
# Online with Gemini API
AGENT_MODE=online
GOOGLE_API_KEY=your_key

# Offline local fallback only
AGENT_MODE=offline
```

Health check:

```bash
curl http://localhost:8000/health
```

#### Single Analysis – `POST /analyze`

Request:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Your service is terrible and I cannot access my account."
  }'
```

Example response:

```json
{
  "sentiment": "negative",
  "emotion": "anger",
  "urgency_score": 92,
  "priority": "P0",
  "reasoning": "Customer reports critical access failure with strong negative language."
}
```

#### Batch Analysis – `POST /batch-analyze`

Request:

```bash
curl -X POST http://localhost:8000/batch-analyze \
  -H "Content-Type: application/json" \
  -d '{
    "texts": [
      "Your service is terrible and I cannot access my account.",
      "The new dashboard looks great, thanks!"
    ]
  }'
```

Response:

```json
{
  "results": [
    {
      "sentiment": "negative",
      "emotion": "anger",
      "urgency_score": 92,
      "priority": "P0",
      "reasoning": "Customer reports critical access failure with strong negative language."
    },
    {
      "sentiment": "positive",
      "emotion": "happiness",
      "urgency_score": 5,
      "priority": "P3",
      "reasoning": "Positive feedback without any issue, very low urgency."
    }
  ]
}
```

### Testing

Run the pytest suite:

```bash
pytest
```

Tests cover:

- **Scoring logic** (`tests/test_scoring.py`)
- **Deterministic priority mapping** (`tests/test_agent.py`)
- **API validation and health endpoint** (`tests/test_api.py`)

### Docker & Cloud Run Deployment

#### Build the image

```bash
cd sentiment-agent
docker build -t sentiment-agent:latest .
```

Run locally:

```bash
docker run --rm -p 8080:8080 \
  -e GOOGLE_API_KEY=your_key \
  -e GEMINI_MODEL=gemini-2.0-flash \
  sentiment-agent:latest
```

#### Deploy to Cloud Run (example with gcloud)

```bash
gcloud builds submit --tag gcr.io/PROJECT_ID/sentiment-agent

gcloud run deploy sentiment-agent \
  --image gcr.io/PROJECT_ID/sentiment-agent \
  --platform managed \
  --region REGION \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_API_KEY=your_key,GEMINI_MODEL=gemini-2.0-flash,ENVIRONMENT=prod
```

### Integration with Other Agents

- **Input**: JSON body with `text` field representing the customer complaint.
- **Output**: Structured JSON with `sentiment`, `emotion`, `urgency_score`, `priority`, and `reasoning`.
- **Triage Agent**: Can call `/analyze` or `/batch-analyze` to enrich complaints before routing.
- **Routing Agent**: Can use `priority` and `urgency_score` to choose queues or channels.

All outputs are deterministic in terms of **priority mapping** and **urgency scoring heuristics**, even though the underlying LLM may be probabilistic. The ADK-based agent and FastAPI layer are cleanly separated to keep the architecture maintainable and production-ready.

