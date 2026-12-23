# Dellivery NDR Rescue — Discovery and Scope

## 1. Business problem and users

Dellivery serves approximately 2,000 D2C brands. Around
18% of COD shipments fail on the first delivery attempt.

The 40-person NDR operations desk currently contacts
customers manually using spreadsheets and phone calls,
reaching approximately 35% of them. Each shipment
returned to origin (RTO) costs the brand INR 150–200.

Primary users:

- Customers: resolve failed deliveries in their preferred
  language.
- NDR operations agents: monitor conversations, handle
  exceptions and take over when necessary.
- Brand operations managers: configure policies and
  monitor rescue performance.
- Dellivery TMS team: ensure reliable and accurate shipment
  updates without duplicate operations.

## 2. Proposed solution and scope

Implement an AI-assisted NDR rescue platform that polls
the TMS sandbox, creates customer conversations, collects
confirmed outcomes and writes them back to the TMS.

Pilot scope:

- English, Hindi, Hinglish and Tamil customer web chat.
- Rescheduling within the permitted delivery window.
- Address correction with house number, landmark and
  pincode serviceability validation.
- COD-to-prepaid payment requests.
- Confirmed refusal and return-to-origin requests.
- One reminder for customers who do not respond.
- STOP opt-out, polite closure and human takeover.
- Operations dashboard, audit timeline and brand policies.
- Consent-based outbound voice follow-up for an authorized
  sandbox test recipient.

Non-scope:

- Real courier dispatch or guaranteed delivery.
- Actual payment processing, refunds or discounts.
- Production WhatsApp Business registration.
- Unrestricted automated calls to real customers.

## 3. Success metrics

The client-defined four-week pilot targets are:

| Metric | Target |
|---|---|
| NDR outreach | Initiate contact within 30 minutes |
| RTO rate | Reduce from 31% to below 24% |
| Re-attempt success | Above 70% |
| Median resolution time | Below 2 hours |
| Cost per rescue | Aim below INR 10 |

Measurement definitions:

- RTO rate: RTO shipments divided by eligible NDR shipments.
- Re-attempt success: delivered shipments divided by
  re-attempted shipments with known final outcomes.
- Rescue action rate: distinct shipments with a verified
  rescue action divided by contacted shipments.
- Resolution time: elapsed time from first contact to
  recorded resolution.
- Cost per rescue: allocated operating cost divided by
  verified rescued shipments.

Recorded rescue actions are not equivalent to confirmed
successful deliveries. Production delivery outcomes and
actual savings require follow-up measurement.

## 4. Constraints, risks and mitigations

| Risk or constraint | Mitigation |
|---|---|
| TMS limit of 30 requests/minute | Rate limiting and pagination |
| Random API failures | Bounded retries and backoff |
| Lost write responses | Idempotency keys and reconciliation |
| Incorrect reschedule | Validation and explicit confirmation |
| Sunday delivery unavailable | Business-rule enforcement |
| Unserviceable address | TMS pincode validation |
| Ambiguous customer message | Safe LLM fallback or human review |
| Customer privacy | PII masking and private credentials |
| Customer opt-out | STOP handling and communication suppression |
| Unanswered conversation | One reminder, then review queue |
| Duplicate outbound call | Persistent attempt reservation |
| Brand-specific restrictions | Configurable policies |

## 5. Implementation trade-offs

Polling is preferred because the client reported that
webhooks can miss events. Deterministic rules handle known
intents and business constraints, while an optional LLM
handles ambiguous language.

The agent cannot independently authorize sensitive shipment
changes. Customer confirmation and validated business rules
control TMS writes.

Unanswered conversations remain visible for operations
review and can recover automatically when customers reply.
Explicit human takeover pauses automatic assistance.

The pilot uses a web chat instead of production WhatsApp
and restricts voice calls to a consenting verified test
recipient.

## 6. Validation and rollout

The supplied 300-conversation offline evaluation achieved
100% outcome and strict behavior accuracy, with 183 correct
rescue actions.

These results demonstrate behavior on the supplied dataset,
not guaranteed accuracy on unseen production conversations.

Before broader rollout, conduct a controlled brand pilot
and measure outreach latency, response rate, final delivery
success, RTO rate, human intervention, opt-out failures,
duplicate operations and actual operating costs.

Reference: Dellivery client brief, kick-off transcript
and assessment requirements.