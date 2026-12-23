# System Architecture — Dellivery NDR Rescue

## Architecture overview

Dellivery NDR Rescue is a modular AI-assisted application
that connects customer conversations, transport management
operations and human exception handling.

```mermaid
flowchart TD
    A[Hosted TMS Sandbox] --> B[NDR Polling Worker]
    B --> C[Conversation Orchestrator]

    D[Customer Web Chat] <--> C

    C --> E[Intent and Entity Extraction]
    E --> F[Optional LLM Fallback]
    E --> G[Business Rules and Brand Policies]
    F --> G

    G --> H[Explicit Confirmation]
    H --> I[Idempotent Action Executor]
    I --> A

    C --> J[(Persistent SQLite Storage)]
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

## 1. Presentation layer

The React and TypeScript frontend provides:

- Operations monitoring and shipment filters.
- WhatsApp-style customer conversations.
- Shipment details and event timelines.
- Human takeover and AI resume.
- Analytics and evaluation results.
- Brand configuration.
- Sandbox demo creation.
- Voice follow-up status.

## 2. API layer

FastAPI exposes REST interfaces for customer conversations,
operations, analytics, brand configuration, demonstrations,
voice management and assessment evaluation.

Operations endpoints require an authorized operations token.

The assessment conversation hooks retain the required
request and response formats.

## 3. Conversation orchestration

The conversation agent follows a structured state-based
workflow.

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
Uncertain operations are handled conservatively rather
than assumed successful.

The agent uses deterministic rules for recognized requests
and an optional LLM fallback for ambiguous language.

The LLM does not directly authorize TMS writes. Proposed
actions must pass business validation, brand restrictions
and confirmation requirements.

## 4. TMS integration

The integration layer implements:

- Paginated NDR retrieval.
- Configured request rate limiting.
- Bounded retry and backoff.
- Idempotency keys for supported operations.
- Persistent operation records.
- Reconciliation following uncertain write responses.
- Pincode serviceability validation.

Polling is used because the client reported that webhooks
can occasionally miss NDR events.

## 5. Data persistence

SQLite provides persistent storage for:

- Conversations and messages.
- Conversation state.
- Shipment operation records.
- Event timelines.
- Brand policies.
- Demo requests.
- Voice-call attempt records.

Stored TMS credentials are encrypted. Private databases
and configuration secrets are excluded from source control.

Persistent records support duplicate prevention across
application restarts.

## 6. Background workers

The background services handle:

### NDR polling

Retrieve eligible NDR events and create conversations
without creating duplicate records.

### Reminder processing

Send one reminder for unanswered conversations.

Conversations without a response subsequently enter the
awaiting-review queue. A late customer reply can recover
the conversation automatically unless a human has taken over.

### Opt-out recovery

Reconcile uncertain STOP write-back operations while
continuing to suppress automated communication.

### Voice follow-up

Detect authorized unanswered sandbox demo conversations,
reserve one persistent call attempt and initiate a Twilio
outbound call.

The worker checks call status and records the lifecycle
in the shipment timeline.

## 7. Voice integration

```mermaid
sequenceDiagram
    participant O as Operations User
    participant D as Database
    participant W as Voice Worker
    participant T as Twilio
    participant C as Verified Test Recipient

    O->>D: Authorize demo voice follow-up
    W->>D: Check reminder and eligibility
    W->>D: Reserve unique attempt
    W->>T: Request outbound call
    T->>C: Play delivery reminder
    T-->>W: Call status
    W->>D: Record outcome and timeline
```

Calls are restricted to explicitly authorized sandbox
demonstrations using a configured verified test recipient.

Customer replies, STOP and human takeover prevent new call
attempts. Uncertain call creation is not blindly retried.

A completed call is not treated as a successful delivery
resolution.

## 8. Safety architecture

Safety controls include:

- PII masking before external AI processing.
- Explicit customer confirmation.
- Deterministic validation of proposed actions.
- Brand-specific permissions.
- Tenant isolation controls.
- STOP communication suppression.
- No unauthorized discounts or refund promises.
- Human takeover and automation pause.
- Private credential storage.

## 9. Engineering trade-offs

### Rule-based agent with optional LLM fallback

Provides predictable handling of common delivery requests
while using AI for ambiguous language.

### SQLite for the pilot

Reduces operational complexity and is suitable for a
controlled demonstration with persistent storage and
a single application process.

A larger production rollout should consider a managed
database and distributed coordination.

### Web chat instead of WhatsApp

Provides a complete testable customer channel without
requiring production WhatsApp Business onboarding.

### Conservative retry behavior

Uncertain external side effects are reconciled or flagged
for review to avoid duplicate shipment updates and calls.

## 10. Current validation status

The application has passed:

- 51 backend unit tests.
- 23 integration checks.
- 300 supplied offline evaluation conversations.
- React production build.
- Live sandbox TMS integration.
- Automatic outbound voice-call demonstration.

Public cloud deployment and final live assessment endpoint
verification are separate release milestones.