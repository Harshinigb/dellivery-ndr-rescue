# Testing and Evaluation — Dellivery NDR Rescue

## 1. Testing overview

The project was validated through automated unit tests,
integration tests, offline conversation evaluation,
live sandbox testing and frontend production builds.

The objective is to verify conversation behavior, reliable
TMS operations, safety controls and end-to-end functionality.

## 2. Final test summary

| Test category | Result |
|---|---:|
| Backend unit tests | 51/51 passed |
| Integration checks | 23/23 passed |
| Offline outcome evaluation | 300/300 passed |
| Strict behavior evaluation | 300/300 passed |
| Frontend production build | Passed |
| Live TMS sandbox testing | Passed |
| Automatic outbound voice call | Passed locally |
| Release security preflight | Passed |

The local automated unit and integration suites passed
74 checks in total.

## 3. Backend unit testing

| Test module | Tests passed |
|---|---:|
| TMS transport and application foundation | 7 |
| LLM fallback | 5 |
| Voice client | 7 |
| Multilingual voice messages | 7 |
| Voice API routes | 6 |
| Voice persistence and eligibility | 10 |
| Voice background worker | 9 |
| Total | 51 |

The tests verify:

- API health.
- Request rate limiting.
- Pagination and cursor validation.
- Retries and Retry-After handling.
- Replay-safe writes.
- LLM classification and PII protection.
- Safe handling of provider failures.
- Voice authorization and tenant isolation.
- Persistent duplicate-call prevention.
- Concurrent voice worker protection.
- STOP, customer reply and human takeover protections.

### Run backend unit tests

From the project root:

```powershell
cd backend

$env:BACKGROUND_ENABLED = "false"
$env:LLM_ENABLED = "false"
$env:EVAL_ENABLED = "false"
$env:DEMO_ENABLED = "false"
$env:VOICE_ENABLED = "false"

python -m unittest discover -s tests -v
```

The test suite uses controlled or mocked external
dependencies rather than initiating real customer calls.

## 4. Integration testing

| Integration suite | Checks passed |
|---|---:|
| Review queue | 6 |
| Brand policy | 6 |
| LLM integration | 7 |
| STOP recovery | 4 |
| Total | 23 |

Important verified behaviors:

- Late customer replies recover conversations automatically.
- Human takeover pauses automated assistance.
- STOP remains effective during human takeover.
- Brand policy restrictions prevent unauthorized actions.
- Revoking a policy before confirmation prevents writes.
- LLM suggestions require explicit confirmation.
- Invalid LLM output cannot authorize TMS actions.
- Lost STOP responses are reconciled safely.
- Permanent write failures are not blindly retried.

### Run integration tests

From the project root:

```powershell
python evaluation/test_review_queue.py
python evaluation/test_brand_policy.py
python evaluation/test_llm_integration.py
python evaluation/test_stop_recovery.py
```

These checks use mocked TMS and model integrations.

## 5. Offline dataset evaluation

The supplied pilot dataset contains 300 sample customer
conversations across four supported languages.

| Language | Samples | Outcome accuracy | Strict accuracy |
|---|---:|---:|---:|
| English | 94 | 100% | 100% |
| Hinglish | 88 | 100% | 100% |
| Hindi | 69 | 100% | 100% |
| Tamil | 49 | 100% | 100% |
| Total | 300 | 100% | 100% |

Final results:

- Outcome accuracy: 300/300.
- Strict behavior accuracy: 300/300.
- Correct rescue actions: 183.
- Human handoffs: 21.
- Core failure categories: none.
- Strict behavior failures: none.
- Live TMS requests: zero.
- External LLM calls: zero.

The offline evaluator uses a mocked TMS, including
lost-write-response scenarios.

### Run the evaluator

Place the authorized sample dataset in the local data
directory and execute:

```powershell
python evaluation/run_outcome_eval.py --dataset data/sample_conversations.jsonl
```

The raw dataset is excluded from the public repository.

Aggregate report:

[summary.json](../evaluation/results/summary.json)

## 6. Live sandbox validation

The following workflows were exercised against the
hosted TMS sandbox:

| Scenario | Verified behavior |
|---|---|
| Customer unreachable | New delivery attempt scheduled |
| Address issue | Validated address write-back |
| COD not ready | Prepaid request recorded |
| Customer refusal | Return-to-origin confirmed |
| STOP message | Customer opt-out recorded |
| Repeated confirmation | No duplicate write-back |
| Lost write response | Reconciliation and replay-safe handling |
| Background polling | Duplicate conversation prevention |
| Human takeover | Automated assistance paused |
| Late reply | Automatic recovery from review queue |

A prepaid request can produce PREPAID_PENDING status.
This represents a payment request, not completed payment.

## 7. Voice-call validation

The outbound voice feature was tested through the actual
application dashboard using a consenting verified test
recipient.

Observed event sequence:

1. Conversation created.
2. Voice test authorized.
3. Customer did not respond.
4. One reminder sent.
5. Conversation entered the awaiting-review queue.
6. A unique voice attempt was reserved.
7. Twilio accepted the outbound call.
8. Call status changed to ringing.
9. Call status changed to in-progress.
10. Call status changed to completed.

The test recipient confirmed receiving the phone call
and hearing the English Dellivery delivery reminder.

No duplicate call was observed during the follow-up check.

The completed call status does not indicate that a
delivery was successfully rescued.

Voice calls remain restricted to authorized sandbox
demonstrations.

![Voice Follow-up](screenshots/voice-follow-up.png)

## 8. Frontend validation

The React and TypeScript production build completed
successfully.

Final observed build results:

- Modules transformed: 2,261.
- JavaScript bundle: approximately 294.66 KB.
- Gzip JavaScript bundle: approximately 89.86 KB.
- CSS bundle: approximately 30.72 KB.
- Build time: approximately 8.93 seconds.

Build duration and bundle sizes may vary with environment
and subsequent source changes.

### Run the production build

```powershell
cd frontend
npm run build
```

## 9. Security verification

Verified controls include:

- Operations endpoint authentication.
- Tenant isolation checks.
- PII masking before model processing.
- STOP opt-out handling.
- Confirmation before shipment changes.
- Brand policy enforcement.
- Persistent duplicate operation prevention.
- Cache and security response headers.
- Voice authorization and recipient restrictions.
- Credential and private-file preflight.

The release scanner completed successfully before final
documentation was added.

Repeat the scan before every public repository release:

```powershell
python release_preflight.py
```

This scanner detects configured credentials and prohibited
files but cannot guarantee the absence of every secret,
visual privacy issue or credential in historical commits.

Screenshots must be reviewed manually before publication.

## 10. Cost evaluation

The baseline cost model assumes:

- Monthly hosting: INR 500.
- Daily conversation volume: 200.
- Human assistance rate: INR 150 per hour.
- Average human assistance duration: 3 minutes.

| Metric | Result |
|---|---:|
| Conversations | 300 |
| Correct rescue actions | 183 |
| Human handoffs | 21 |
| Allocated hosting cost | INR 25.00 |
| Human assistance cost | INR 157.50 |
| Estimated total cost | INR 182.50 |
| Estimated cost per rescue action | INR 1.00 |

Reproduce the calculation:

```powershell
python evaluation/cost_analysis.py `
    --hosting 500 `
    --daily-volume 200 `
    --human-hourly 150 `
    --human-minutes 3 `
    --channel-cost 0 `
    --model-cost 0
```

The cost model excludes actual paid LLM usage and outbound
voice charges. Production pricing and final delivery
outcomes require separate measurement.

[Cost report](../evaluation/results/cost_analysis.json)

## 11. Known limitations

- The 100% accuracy result applies to the supplied
  offline dataset, not unseen production conversations.
- The customer communication channel is a web chat,
  not a production WhatsApp Business integration.
- Voice demonstrations are limited to an authorized
  verified sandbox test recipient.
- Actual multilingual voice playback was not validated
  for all supported languages.
- Recorded rescue actions are not independently verified
  completed deliveries.
- Aggregate business savings are estimates.
- Public cloud deployment and final live evaluation
  endpoint verification remain pending.

## 12. Conclusion

The local implementation satisfies the tested functional
requirements for multilingual NDR rescue, reliable TMS
write-back, operations monitoring, safety controls,
evaluation and configurable brand policies.

Final deployment and independent assessment remain
necessary before claiming production readiness.