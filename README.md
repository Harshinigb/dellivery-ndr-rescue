# Dellivery NDR Rescue

An AI-powered multilingual delivery rescue platform that
automates failed-delivery conversations, validates customer
requests and securely updates the Transport Management
System (TMS).

Built as a Forward Deployed Engineer (FDE) project.

## Evaluation highlights

| Metric | Result |
|---|---:|
| Backend unit tests | 51/51 passed |
| Integration checks | 23/23 passed |
| Conversations evaluated | 300 |
| Outcome accuracy | 100% |
| Strict behavior accuracy | 100% |
| Correct rescue actions | 183 |
| Estimated cost per rescue action | INR 1.00 |
| Supported customer languages | 4 |
| Outbound voice call | Successfully tested locally |

Evaluation accuracy is measured on the supplied offline
dataset using a mocked TMS. These results do not guarantee
the same accuracy on unseen production conversations.

## Problem statement

Approximately 18% of Dellivery's COD shipments fail on
their first delivery attempt. The operations desk manually
contacts customers to resolve these failures.

Each shipment that becomes a return-to-origin (RTO)
costs the brand approximately INR 150–200.

Dellivery NDR Rescue reduces manual intervention by
automating customer conversations, collecting confirmed
delivery outcomes and updating the TMS reliably.

## Key features

### Intelligent conversation agent

- Multilingual conversations in English, Hinglish,
  Hindi and Tamil.
- Reason-specific conversation openings.
- Intent recognition and structured information extraction.
- Deterministic business rules with optional LLM fallback.
- Explicit customer confirmation before shipment changes.
- Safe handling of refusal, abuse and off-topic messages.

### Automated delivery rescue

- Schedule another delivery attempt.
- Correct delivery addresses and collect landmarks.
- Validate pincodes and serviceability.
- Request COD-to-prepaid conversion.
- Confirm return-to-origin requests.
- Send one reminder for unanswered conversations.
- Recover automatically when customers reply late.

### Reliable TMS integration

- Paginated NDR polling.
- 30-request-per-minute rate limiting.
- Retry and backoff handling.
- Idempotent shipment updates.
- Reconciliation of uncertain write responses.
- Duplicate operation prevention.
- Persistent shipment timelines.

### Operations console

- Live shipment queue with search and filters.
- Conversation and timeline inspection.
- Human takeover and AI resume controls.
- Contacted, resolved and rescued shipment metrics.
- Median resolution time.
- Business impact and AI usage analytics.
- Brand-specific tone, language and action policies.

### Outbound voice follow-up

- Automatic calls for eligible unanswered demo conversations.
- Twilio Voice API integration.
- Explicit authorization for a verified test recipient.
- Persistent duplicate-call prevention.
- Call status monitoring and audit timeline.
- Customer reply, STOP and human takeover block new calls.

The voice feature is restricted to authorized sandbox
demonstrations. It is not an unrestricted production
customer-calling service.

## System architecture

```mermaid
flowchart TD
    A[Hosted TMS Sandbox] -->|Paginated NDR polling| B[NDR Polling Worker]
    B --> C[Conversation Orchestrator]

    D[Customer Web Chat] <-->|Customer messages and replies| C

    C --> E[Intent Detection and Entity Extraction]
    E --> F[Optional LLM Fallback]
    E --> G[Business Rules and Brand Policies]
    F --> G

    G --> H[Customer Confirmation]
    H --> I[Idempotent Action Executor]
    I -->|Verified write-back| A

    C --> J[(SQLite Database)]
    I --> J

    K[Reminder Worker] --> C
    K --> L[Voice Follow-up Worker]
    L --> M[Twilio Voice API]

    M --> L
    L --> J

    N[Operations Dashboard] <-->|Review and takeover| C
    J --> N

    O[Analytics Dashboard] --> J
```

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI | Rule-based orchestration and Groq LLM fallback |
| External integration | Hosted TMS REST API, HTTPX |
| Voice integration | Twilio Voice API and TwiML |
| Testing | Python unittest, integration scripts, offline evaluator |
| Version control | Git and GitHub |

## Project screenshots

### 1. Operations dashboard

Live shipment monitoring, conversation status, rescue
metrics and resolution time.

![Operations Dashboard](docs/screenshots/operations-dashboard.png)

### 2. Advanced shipment filters

Filter shipments by status, language, failure reason,
assistance mode and brand.

![Shipment Filters](docs/screenshots/shipment-filters.png)

### 3. Shipment details and human takeover

Inspect customer conversations, delivery exceptions,
audit timelines and human takeover controls.

![Shipment Details](docs/screenshots/shipment-details.png)

### 4. Automated delivery rescheduling

The customer confirms a new delivery slot and the agent
updates the shipment through the TMS.

![Customer Chat](docs/screenshots/customer-chat.png)

### 5. Multilingual customer assistance

Native Hindi conversation demonstrating a confirmed
prepaid payment request.

![Hindi Conversation](docs/screenshots/hindi-conversation.png)

### 6. Rescue intelligence and analytics

Operational metrics, TMS write-back performance,
business impact estimates and AI usage analytics.

![Analytics Dashboard](docs/screenshots/analytics-dashboard.png)

### 7. Brand-specific policies

Configure agent tone, permitted actions and supported
languages independently for each brand.

![Brand Settings](docs/screenshots/brand-settings.png)

### 8. Interactive demo workspace

Create synthetic delivery exceptions in the TMS sandbox
and test the rescue agent.

![Demo Creator](docs/screenshots/demo-creator.png)

### 9. Automated outbound voice follow-up

Successfully completed outbound voice reminder to an
authorized sandbox test recipient.

![Voice Follow-up](docs/screenshots/voice-follow-up.png)

> Screenshots represent sandbox demonstrations. Recorded
> rescue actions do not guarantee successful deliveries
> or actual financial savings.

## Delivery rescue workflow

1. The polling worker retrieves open NDR events from the TMS.
2. The agent creates a conversation based on the failure reason.
3. The customer responds through the web chat.
4. The agent detects intent and extracts the required details.
5. Business rules and brand policies validate the requested action.
6. The agent asks the customer to confirm the proposed change.
7. The action executor updates the TMS using idempotent operations.
8. The result is verified and recorded in the shipment timeline.
9. Operations metrics reflect the recorded outcome.

For unanswered conversations, the agent sends one reminder
and then places the conversation in the review queue.
Authorized voice demonstrations can trigger one outbound
call. Late customer replies can resume automated assistance
unless a human operator has taken over.

## Project structure

```text
dellivery-ndr-rescue/
├── backend/
│   ├── app/
│   │   ├── agent/
│   │   ├── integrations/
│   │   ├── routes/
│   │   ├── background_tasks.py
│   │   ├── conversation_service.py
│   │   ├── voice_worker.py
│   │   ├── voice_store.py
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   └── package.json
├── evaluation/
│   ├── run_outcome_eval.py
│   ├── cost_analysis.py
│   └── results/
├── docs/
│   ├── discovery.md
│   ├── architecture.md
│   ├── testing.md
│   ├── deployment.md
│   └── screenshots/
├── .env.example
├── .gitignore
├── .dockerignore
├── Dockerfile
├── preflight.py
├── release_preflight.py
├── ARCHITECTURE.md
└── README.md
```

## Local installation

### Prerequisites

- Python
- Node.js and npm
- Git
- TMS sandbox API key
- Optional Groq and Twilio credentials

### 1. Python environment

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

### 2. Environment configuration

Create a local `.env` file from `.env.example` if one does
not already exist.

Configure the TMS credentials, operations authentication
token and application encryption key.

LLM, background workers, demo mode and voice functionality
are configurable through environment flags.

Never commit real credentials.

### 3. Start the backend

```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend health:

http://127.0.0.1:8000/api/health

API documentation:

http://127.0.0.1:8000/docs

### 4. Start the frontend

In a separate terminal, from the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open:

http://localhost:5173

### 5. Production frontend build

From the project root:

```powershell
cd frontend
npm run build
```

## Assessment API endpoints

The application supports the required evaluation hooks.

### Start a conversation

`POST /api/eval/conversations`

Request:

```json
{
  "awb": "YOUR_SANDBOX_AWB",
  "tms_api_key": "YOUR_SANDBOX_API_KEY"
}
```

Response structure:

```json
{
  "conversation_id": "generated_conversation_id",
  "messages": [
    {
      "text": "Agent opening message"
    }
  ]
}
```

### Send a customer message

`POST /api/eval/conversations/{id}/messages`

Replace `{id}` with the returned `conversation_id`.

Request:

```json
{
  "text": "Please deliver tomorrow evening"
}
```

Response structure:

```json
{
  "messages": [
    {
      "text": "Agent response"
    }
  ]
}
```

Evaluation hooks are enabled through `EVAL_ENABLED=true`.
The endpoints return agent responses after the necessary
processing and TMS action handling.

## Safety and privacy

- PII masking before external LLM processing.
- Encrypted stored TMS credentials.
- Authorized access to operations endpoints.
- Per-tenant and per-brand isolation controls.
- Explicit confirmation before shipment changes.
- No promises of discounts, refunds or free delivery.
- STOP opt-out enforcement.
- Human takeover pauses automatic conversation handling.
- Persistent duplicate-write prevention.
- Conservative handling of uncertain voice-call requests.

The public repository excludes real credentials, private
databases, raw customer datasets and temporary webhook URLs.

## Evaluation

The project was evaluated against all 300 supplied sample
conversations in English, Hinglish, Hindi and Tamil.

| Language | Conversations | Outcome accuracy |
|---|---:|---:|
| English | 94 | 100% |
| Hinglish | 88 | 100% |
| Hindi | 69 | 100% |
| Tamil | 49 | 100% |
| Total | 300 | 100% |

- Strict behavior accuracy: 100%.
- Correct rescue actions: 183.
- Core outcome failures: 0.
- Strict behavior failures: 0.
- Live TMS requests during offline evaluation: 0.

Run the evaluation from the project root after placing the
authorized pilot dataset in `data/sample_conversations.jsonl`:

```powershell
python evaluation/run_outcome_eval.py --dataset data/sample_conversations.jsonl
```

The raw pilot dataset is intentionally excluded from
the public repository.

Aggregate results:

[Evaluation summary](evaluation/results/summary.json)

## Cost analysis

The baseline cost model uses:

- Monthly hosting assumption: INR 500.
- Daily conversation volume: 200.
- Human assistance: INR 150 per hour.
- Average human assistance time: 3 minutes.

| Metric | Result |
|---|---:|
| Evaluated conversations | 300 |
| Correct rescue actions | 183 |
| Human handoffs | 21 |
| Allocated hosting cost | INR 25.00 |
| Human assistance cost | INR 157.50 |
| Estimated total cost | INR 182.50 |
| Estimated cost per rescue action | INR 1.00 |

The estimates exclude paid LLM usage and outbound voice
charges. Actual operational costs depend on deployment,
provider pricing, usage and customer outcomes.

[Cost analysis report](evaluation/results/cost_analysis.json)

## Testing

Validated locally:

- 51 backend unit tests.
- 23 integration checks.
- 300 offline outcome evaluation cases.
- 300 strict behavior evaluation checks.
- React production build.
- Live sandbox TMS integration.
- Automatic Twilio outbound call and English audio playback.
- Duplicate-call prevention.
- Release credential preflight.

Run the backend unit suite with live services disabled:

```powershell
cd backend
$env:BACKGROUND_ENABLED = "false"
$env:VOICE_ENABLED = "false"
$env:LLM_ENABLED = "false"
$env:EVAL_ENABLED = "false"
$env:DEMO_ENABLED = "false"
python -m unittest discover -s tests -v
```

Run the release safety check from the project root:

```powershell
python release_preflight.py
```

## Business impact

The solution aims to reduce manual NDR handling,
improve customer response times and prevent avoidable
returns.

Recorded rescue actions represent successful operational
interventions, not independently confirmed deliveries.

Actual RTO reduction, delivery success and financial
savings must be measured during a controlled production
pilot.

## Documentation

- [Discovery and scoping](docs/discovery.md)
- [System architecture](ARCHITECTURE.md)
- [Testing and evaluation](docs/testing.md)
- [Deployment guide](docs/deployment.md)

## Deployment

The application is deployed on Render using a multi-stage
Docker build that packages the compiled React frontend
and FastAPI backend in a single web service.

## Live Demo

- Application: https://dellivery-ndr-rescue-l3d7.onrender.com/
- API Documentation: https://dellivery-ndr-rescue-l3d7.onrender.com/docs
- Health Check: https://dellivery-ndr-rescue-l3d7.onrender.com/api/health

### Deployment Status

- Frontend and backend deployed successfully on Render.
- Live TMS integration and pagination verified.
- Both mandatory evaluation API endpoints tested successfully.
- Sandbox delivery rescheduling and write-back verified.
- Twilio voice follow-up successfully tested locally.
- Hosted voice configuration accepted.
- Completed hosted outbound voice call remains unverified.

The free Render instance uses ephemeral SQLite storage
and may experience cold-start delays. Restarts, redeployments
and spin-downs may erase locally stored conversation and
operation history. Background workers run while the service
is active. Production deployment requires persistent storage
and reliable always-on worker infrastructure.

## AI Usage Log

AI-assisted development tools were used during the
design, implementation and testing of this project.

| Tool | Usage |
|---|---|
| ChatGPT | Requirement analysis and architecture planning |
| ChatGPT | Backend and frontend code generation and modification |
| ChatGPT | Test generation, debugging and troubleshooting |
| ChatGPT | Evaluation analysis, documentation and deployment guidance |
| Groq LLM | Runtime intent interpretation for ambiguous customer messages |

Applied AI-assisted implementation suggestions,
configured the integrations, ran the tests, verified sandbox
operations and tested the deployed application.

Runtime LLM suggestions cannot directly authorize TMS
write-back operations. Proposed actions are subject to
deterministic business rules, brand permissions and
customer confirmation requirements.


## Reviewer and Test Access

### Live Application

https://dellivery-ndr-rescue-l3d7.onrender.com/

### Automated Evaluation

Both mandatory assessment endpoints are enabled on the
hosted deployment. Evaluators can use their own TMS sandbox
API key and AWB to initiate and test customer conversations
using the request formats described above. An operations
token is not required for these evaluation hooks.

Interactive API documentation:

https://dellivery-ndr-rescue-l3d7.onrender.com/docs

### Operations Dashboard

https://dellivery-ndr-rescue-l3d7.onrender.com/#/ops

The operations dashboard requires an authorized operations
token. Live reviewer access must be arranged through a
secure private channel; no shared production or privileged
token is published in this repository.

For local testing, configure your own `OPS_TOKEN` and sandbox
credentials using the provided `.env.example` and setup
instructions. Open the operations dashboard and enter the
configured token when prompted.

### Hosting Notes

The application is hosted on Render's free service tier.
Initial requests may experience cold-start delays. The app
can run without local servers or tunnels, but free hosting
does not guarantee continuous uptime or durable data.

## Author

**Harshini GB**

Forward Deployed Engineer Project  

GitHub: https://github.com/Harshinigb
