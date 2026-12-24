# System Architecture - Dellivery NDR Rescue

## Architecture Overview

Dellivery NDR Rescue is a modular AI-assisted application
designed to resolve Non-Delivery Reports (NDRs) by connecting
customer conversations, transport management operations,
automated follow-ups and human exception handling.

The system combines deterministic business rules with an
optional Large Language Model (LLM) fallback to provide
controlled and reliable multilingual delivery assistance.

```mermaid
flowchart TD
    A[Hosted TMS Sandbox] --> B[NDR Polling Worker]
    B --> C[Conversation Orchestrator]

    D[Customer Web Chat] <--> C

    C --> E[Intent and Entity Extraction]
    E --> F[Optional LLM Fallback]
    E --> G[Business Rules and Brand Policies]
    F --> G

    G --> H[Explicit Customer Confirmation]
    H --> I[Idempotent Action Executor]
    I --> A

    C --> J[(SQLite Storage)]
    I --> J

    K[Reminder Worker] --> C
    K --> L[Voice Follow-up Worker]
    L --> M[Twilio Voice API]
    M --> L
    L --> J

    N[Operations Console] <--> C
    J --> N
    J --> O[Analytics Dashboard]
```

---

## 1. Presentation Layer

The presentation layer is developed using React, TypeScript
and Vite.

The frontend provides the following interfaces:

- Operations monitoring dashboard.
- Shipment search and advanced filters.
- WhatsApp-style customer conversations.
- Shipment details and event timelines.
- Human takeover and AI resume controls.
- Operational analytics and evaluation results.
- Brand-specific configuration.
- Sandbox demo shipment creation.
- Voice follow-up authorization and call status.

The frontend communicates with the FastAPI backend through
REST API requests.

Operations functionality is protected using an authorized
operations token.

Customer conversations are accessed using private
conversation identifiers.

---

## 2. API Layer

FastAPI provides the REST API interfaces for:

- Customer conversations.
- Operations monitoring.
- Shipment management.
- Analytics.
- Brand configuration.
- Sandbox demonstrations.
- Voice management.
- Assessment evaluation.
- Application health monitoring.

FastAPI also provides interactive API documentation through
Swagger UI.

### Mandatory Assessment Endpoints

The following endpoints preserve the request and response
formats specified in the assessment.

#### Start a conversation

```http
POST /api/eval/conversations
```

Request body:

```json
{
  "awb": "SHIPMENT_AWB",
  "tms_api_key": "SANDBOX_API_KEY"
}
```

Response structure:

```json
{
  "conversation_id": "CONVERSATION_ID",
  "messages": [
    {
      "text": "Agent response"
    }
  ]
}
```

#### Send a customer message

```http
POST /api/eval/conversations/{id}/messages
```

Request body:

```json
{
  "text": "Please deliver tomorrow morning"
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

The message endpoint processes the customer input and
completes any applicable confirmed TMS operation before
returning the resulting agent response.

Evaluation endpoints are controlled through the
`EVAL_ENABLED` environment variable.

---

## 3. Conversation Orchestration

The conversation agent follows a structured state-based
workflow.

It identifies the shipment failure reason, selects the
appropriate conversation strategy and collects the
information required to resolve the failed delivery.

Supported resolution workflows include:

- Delivery rescheduling.
- Address correction.
- Landmark collection.
- Pincode validation and serviceability checking.
- Switching from COD to prepaid payment.
- Return-to-origin confirmation.
- Human review.
- Customer communication opt-out.

### Conversation State Workflow

The following diagram represents the main logical
conversation transitions.

```mermaid
stateDiagram-v2
    [*] --> AwaitingReply

    AwaitingReply --> Collecting: Customer replies

    Collecting --> AwaitingConfirmation: Valid proposal

    AwaitingConfirmation --> Executing: Customer confirms

    AwaitingConfirmation --> Collecting: Customer rejects

    Executing --> Resolved: Verified operation

    AwaitingReply --> AwaitingReview: No reply after reminder

    AwaitingReview --> Collecting: Late customer reply

    AwaitingReview --> HumanReview: Manual takeover

    HumanReview --> Collecting: Resume agent
```

STOP and polite closure provide separate exit paths.

Uncertain external operations are handled conservatively
rather than being assumed successful.

### Hybrid Intent Detection

The agent supports four customer conversation languages:

- English.
- Hindi.
- Hinglish.
- Tamil.

Recognized requests are handled through deterministic
intent classification, entity extraction and response
templates.

When customer input is ambiguous, an optional Groq LLM
fallback proposes a structured interpretation.

```mermaid
flowchart TD
    A[Customer Message] --> B[Safety and Opt-out Checks]

    B --> C[Deterministic Intent Recognition]

    C --> D{Intent Recognized?}

    D -->|Yes| E[Structured Action Proposal]

    D -->|No| F[PII Masking]

    F --> G[Optional Groq LLM Fallback]

    G --> E

    E --> H[Business Rule Validation]

    H --> I{Action Permitted?}

    I -->|No| J[Clarification or Human Review]

    I -->|Yes| K[Request Customer Confirmation]

    K --> L{Confirmed?}

    L -->|Yes| M[Execute TMS Operation]

    L -->|No| N[Collect Corrected Information]
```

The LLM cannot directly authorize TMS write-backs.

Every proposed delivery action must pass deterministic
business rules, applicable brand restrictions and customer
confirmation requirements before execution.

---

## 4. TMS Integration

The TMS integration layer communicates with the hosted
Dellivery sandbox.

The transport client implements:

- Paginated NDR retrieval.
- Request rate limiting.
- Bounded retries and exponential backoff.
- Handling of temporary API failures.
- Idempotency keys for supported write operations.
- Operation tracking and reconciliation.
- Pincode serviceability validation.
- Duplicate shipment and conversation prevention.

The sandbox API rate limit is 30 requests per minute.

Polling is used because the client reported that webhooks
can occasionally miss NDR events.

### Write-back Workflow

```mermaid
sequenceDiagram
    participant C as Customer
    participant A as Agent
    participant R as Business Rules
    participant E as Action Executor
    participant T as TMS Sandbox
    participant D as SQLite

    C->>A: Request delivery change

    A->>R: Validate proposed action

    R-->>A: Validated proposal

    A->>C: Request explicit confirmation

    C->>A: Confirm action

    A->>E: Execute approved operation

    E->>D: Reserve operation record

    E->>T: Write using idempotency key

    T-->>E: Operation result

    E->>D: Record verified result and timeline

    E-->>A: Operation outcome

    A-->>C: Communicate confirmed result
```

If a write response is lost or uncertain, the executor
uses the supported reconciliation and idempotency mechanisms
rather than blindly performing duplicate write operations.

The agent does not report successful resolution unless the
operation outcome supports that result.

---

## 5. Data Persistence and Data Model

SQLite is used as the pilot application's database.

The database stores conversation information, shipment
operation history, brand configuration and workflow state.

Private databases and configuration secrets are excluded
from source control.

Stored TMS credentials are encrypted.

### Logical Data Model

The following table describes the application's logical
entities and their responsibilities. It represents the
conceptual data model rather than exact database DDL.

| Entity | Purpose | Relationships |
|---|---|---|
| Tenant | Represents an isolated TMS integration context | Associated with shipments and brand policies |
| Shipment | Identifies an NDR using tenant context and AWB | Associated with conversations and operations |
| Conversation | Stores language, state and resolution progress | Contains multiple messages |
| Message | Stores customer, agent and human interactions | Belongs to a conversation |
| Operation | Tracks TMS requests, idempotency keys and outcomes | Associated with a shipment |
| Timeline Event | Records important workflow and operational events | Associated with a shipment |
| Brand Policy | Defines permitted actions, languages and tone | Applied within the relevant brand and tenant context |
| Demo Request | Tracks synthetic shipment creation | Associated with a demo conversation |
| Voice Attempt | Tracks authorization, call lifecycle and provider status | Associated with an authorized demo conversation |

### Entity Relationship Diagram

```mermaid
erDiagram
    TENANT ||--o{ SHIPMENT : contains

    TENANT ||--o{ BRAND_POLICY : configures

    SHIPMENT ||--o{ CONVERSATION : associates

    CONVERSATION ||--o{ MESSAGE : contains

    SHIPMENT ||--o{ OPERATION : records

    SHIPMENT ||--o{ TIMELINE_EVENT : generates

    CONVERSATION ||--o| DEMO_REQUEST : associated_with

    CONVERSATION ||--o| VOICE_ATTEMPT : authorizes
```

### Storage Limitations

SQLite supports duplicate prevention and recovery when
the database file is preserved.

The Render free deployment uses ephemeral filesystem
storage.

Restarts, redeployments and service spin-downs can result
in the loss of local conversation history, operation
records and other stored state.

Therefore, the hosted demonstration does not provide
production-grade durability guarantees.

A production deployment should use persistent database
storage, backups and reliable background worker coordination.

---

## 6. Background Workers

The background services support automated NDR ingestion,
reminders, opt-out recovery and voice follow-up processing.

### NDR Polling Worker

The polling worker:

- Retrieves eligible NDR events from the TMS sandbox.
- Processes paginated results.
- Creates corresponding customer conversations.
- Prevents duplicate conversation creation.
- Records operational polling statistics.

### Reminder Worker

The reminder worker sends one reminder for unanswered
conversations.

Conversations without a response subsequently enter the
awaiting-review queue.

A late customer response can recover the conversation
automatically unless a human operator has taken over.

### Opt-out Recovery Worker

The opt-out recovery worker reconciles uncertain STOP
write-back operations while continuing to suppress
automated customer communication.

### Voice Follow-up Worker

The voice worker:

- Detects eligible authorized sandbox demo conversations.
- Waits until the unanswered reminder period has elapsed.
- Reserves a unique call attempt.
- Initiates an outbound Twilio call.
- Retrieves provider call status.
- Records the call lifecycle in the shipment timeline.
- Avoids blindly repeating uncertain call requests.

Background workers are controlled through environment
configuration.

---

## 7. Voice Integration

The optional voice follow-up feature integrates with
Twilio Programmable Voice.

Calls are restricted to explicitly authorized sandbox
demonstrations and a configured verified test recipient.

```mermaid
sequenceDiagram
    participant O as Operations User
    participant D as Database
    participant W as Voice Worker
    participant T as Twilio
    participant A as Application TwiML Endpoint
    participant C as Verified Test Recipient

    O->>D: Authorize demo voice follow-up

    W->>D: Check unanswered reminder and eligibility

    W->>D: Reserve unique call attempt

    W->>T: Request outbound call

    T->>A: Retrieve TwiML instructions

    A-->>T: Return delivery reminder instructions

    T->>C: Play delivery reminder

    W->>T: Retrieve call status

    T-->>W: Provider call status

    W->>D: Record outcome and timeline
```

Safety restrictions include:

- Explicit test-call authorization.
- Sandbox demonstration eligibility.
- Verified test recipient only.
- One reserved call attempt per demo.
- Customer reply prevents new follow-up calls.
- STOP prevents new automated calls.
- Human takeover prevents new automated calls.
- Uncertain call creation is not blindly retried.

A completed voice call is not treated as a successful
delivery resolution.

### Voice Verification

The voice integration was successfully demonstrated locally,
including an actual outbound call and lifecycle recording.

Hosted configuration was accepted, but completion of an
outbound voice call on Render has not been verified.

---

## 8. Safety and Privacy Architecture

The application incorporates safety controls at multiple
stages of conversation processing and TMS integration.

### PII Protection

Personally identifiable information is masked before
external LLM processing.

Credentials are loaded through environment variables and
are not intentionally included in external AI requests,
application logs or committed configuration files.

### Explicit Confirmation

Customer-facing delivery actions require confirmation
before applicable TMS write-back operations.

### Business Validation

Proposed actions are validated against deterministic
delivery constraints and applicable brand policies.

The agent does not allow the LLM to bypass these checks.

### Brand Restrictions

Brand-specific configuration controls:

- Permitted actions.
- Supported languages.
- Conversation tone.

The current brand policy is checked before executing
confirmed delivery actions.

### Customer Opt-out

A STOP request suppresses automated communication.

The opt-out mechanism remains effective during human
takeover and pending write-back reconciliation.

### Human Takeover

Operations users can pause automated conversation handling
and take over customer interactions.

Automation can be resumed through the authorized
operations workflow.

### Additional Controls

- Operations authentication.
- Tenant isolation.
- Private conversation identifiers.
- Encrypted stored TMS credentials.
- Security response headers.
- No unauthorized discounts or refund promises.
- No automatic production customer voice calls.

---

## 9. Deployment Architecture

The application is packaged using a multi-stage Docker
build.

The build compiles the React frontend and packages it
with the FastAPI backend.

The FastAPI production entry point serves both the
REST APIs and compiled frontend.

```mermaid
flowchart TD
    A[Public GitHub Repository] --> B[Render Docker Build]

    B --> C[Node.js Frontend Build]

    C --> D[Compiled React Frontend]

    B --> E[Python FastAPI Runtime]

    D --> E

    E --> F[Render Web Service]

    G[Customer Browser] -->|HTTPS| F

    H[Operations Browser] -->|HTTPS| F

    I[Assessment Test Client] -->|HTTPS REST API| F

    F --> J[(SQLite Storage)]

    F --> K[Hosted TMS Sandbox]

    F --> L[Groq LLM API]

    F --> M[Twilio Voice API]
```

### Live Deployment

- Application:
  https://dellivery-ndr-rescue-l3d7.onrender.com/

- Swagger API Documentation:
  https://dellivery-ndr-rescue-l3d7.onrender.com/docs

- API Health Endpoint:
  https://dellivery-ndr-rescue-l3d7.onrender.com/api/health

### Deployment Configuration

Sensitive configuration is supplied using Render
environment variables.

The public GitHub repository does not include the
application's private `.env` file or SQLite database.

The application runs as a single Uvicorn process in
the hosted demonstration environment.

### Hosting Limitations

The free Render deployment has the following limitations:

- Cold-start delays following inactivity.
- Ephemeral local filesystem storage.
- Limited CPU and memory resources.
- Background processing depends on the service being active.
- No production-grade uptime or persistence guarantees.

A production deployment should introduce managed persistent
storage, always-on background processing, application
monitoring and appropriate infrastructure capacity.

---

## 10. Engineering Trade-offs

### 10.1 Rule-based Agent with Optional LLM Fallback

Deterministic processing provides predictable handling
of common delivery requests.

Using the LLM only as a fallback reduces unnecessary
model usage and helps control operational cost.

The trade-off is that novel or ambiguous customer
requests may require clarification or human assistance.

### 10.2 SQLite for the Pilot

SQLite reduces deployment and operational complexity.

It is suitable for controlled testing with a single
application process and preserved database storage.

For larger production workloads, a managed relational
database and distributed coordination would improve
durability and scalability.

### 10.3 Web Chat Instead of WhatsApp

A WhatsApp-style web chat provides a complete and
testable customer channel without requiring production
WhatsApp Business onboarding or template approval.

A production implementation could integrate an approved
WhatsApp messaging provider.

### 10.4 Polling Instead of Webhooks

Polling simplifies sandbox integration and can recover
NDR events that might otherwise be missed.

The trade-off is additional API usage and a delay between
event creation and ingestion.

Rate limiting and pagination help manage these costs.

A production system could use webhooks as its primary
event source with reconciliation polling as a fallback.

### 10.5 Conservative Retry Behavior

Uncertain external side effects are reconciled or
flagged for review to prevent duplicate shipment changes
and voice calls.

This approach prioritizes correctness and customer safety
over aggressive automatic retries.

### 10.6 Single-Service Cloud Deployment

Serving the frontend and backend through one Dockerized
web service simplifies deployment and eliminates the need
to maintain separate frontend and backend hosting services.

The trade-off is shared compute resources and limited
independent scalability.

### 10.7 Sandbox-only Voice Calls

Restricting voice calls to an authorized verified
test recipient demonstrates the feature without contacting
real customer numbers.

A production rollout would require verified consent,
communication policy enforcement, cost controls and
additional provider configuration.

---

## 11. Evaluation and Validation

The application has passed the following checks:

| Verification | Result |
|---|---|
| Backend unit tests | 51/51 passed |
| Integration checks | 23 passed |
| Offline conversation evaluation | 300/300 passed |
| Outcome accuracy on supplied dataset | 100% |
| Strict behavior accuracy on supplied dataset | 100% |
| Correct rescue actions | 183 |
| Human handoffs in evaluation | 21 |
| Estimated baseline cost per rescue action | INR 1.00 |
| React production build | Passed |
| Release security preflight | Passed |
| Live Render deployment | Verified |
| Live TMS polling | Verified |
| Deployed assessment endpoints | Verified |
| Hosted sandbox delivery rescheduling | Verified |
| Local outbound voice demonstration | Verified |
| Hosted outbound call completion | Not verified |

During live deployment testing, the TMS polling worker
retrieved 2,020 NDR records across 41 pages.

Both mandatory assessment endpoints were tested against
the hosted deployment, including customer confirmation
and sandbox delivery rescheduling.

The reported evaluation accuracy applies to the supplied
offline dataset and does not guarantee hidden-test accuracy.

Recorded rescue actions represent successful action
selection or confirmed sandbox operations, not verified
real-world parcel deliveries.

The estimated baseline cost excludes paid model and
voice-channel charges.

---

## 12. Production Rollout Considerations

Before a production rollout, the following improvements
should be considered:

- Managed persistent relational database.
- Always-on background worker infrastructure.
- Monitoring and alerting for TMS failures.
- Database backups and disaster recovery.
- Production messaging channel integration.
- Stronger role-based access controls.
- Customer consent management.
- Application load and reliability testing.
- Real-world multilingual conversation evaluation.
- Production LLM and communication cost monitoring.

### Week-One Success Metrics

The initial production rollout should measure:

- Return-to-origin rate.
- Re-attempt delivery success rate.
- Customer response rate.
- Confirmed rescue action rate.
- Time to resolve NDR events.
- Human escalation rate.
- TMS write-back reliability.
- Duplicate write and call incidents.
- Customer opt-out compliance.
- Cost per successfully rescued shipment.

The primary objective is to reduce unnecessary returns
while maintaining customer safety and operational accuracy.

---

## 13. Supporting Documentation

Additional project documentation:

- [README](README.md)
- [Discovery Note](docs/discovery.md)
- [Deployment Guide](docs/deployment.md)
- [Testing Documentation](docs/testing.md)
- [Evaluation Documentation](evaluation/README.md)