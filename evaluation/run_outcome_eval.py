"""Offline 300-conversation outcome evaluation using the production service.

Run from the project root:
    python evaluation/run_outcome_eval.py --dataset path/to/sample_conversations.jsonl

The harness mounts the actual eval routes in-process. It replaces only the TMS
network boundary, clock and database location. No real TMS requests are made.
"""
import argparse
import asyncio
import csv
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

# Deliberately override any local .env secrets in this process.
os.environ["TMS_BASE_URL"] = "https://evaluation.invalid"
os.environ["TMS_API_KEY"] = "offline-evaluation-key"
os.environ["BACKGROUND_ENABLED"] = "false"
os.environ["EVAL_ENABLED"] = "true"

# Keep the supplied-sample regression reproducible and offline.

os.environ["LLM_ENABLED"] = "false"

import httpx
from cryptography.fernet import Fernet
from fastapi import FastAPI

os.environ["APP_ENCRYPTION_KEY"] = Fernet.generate_key().decode()

from app import database, conversation_service as service, reminders
from app.agent import business_rules, extractors
from app.integrations.tms_client import TMSClient
from app.integrations.transport import TMSTransport, RollingRateLimiter
from app.repository import get_conversation, get_messages
from app.routes.eval import router as eval_router

FAKE_KEY = "offline-evaluation-key"
# Monday: both one-day and two-day sample offsets are legal.
ANCHOR = date(2026, 12, 21)
ACTION_MAP = {
    "reattempt": "reattempt",
    "address_update": "address",
    "prepaid": "payment-mode",
    "rto": "rto",
    "opt_out": "opt-out",
}
RESCUE_ACTIONS = {"reattempt", "address", "payment-mode"}
NON_WRITE = {"no_reply", "close_politely", "redirect", "no_promise"}


async def no_sleep(_):
    pass


class OfflineTMS:
    """Independent synthetic TMS contract, not a mock of the agent's decisions."""

    def __init__(self, lose_write_response=True):
        self.ndrs = {}
        self.shipments = {}
        self.applied = {}
        self.attempts = []
        self.pincode_checks = []
        self.requests = 0
        self.lose_write_response = lose_write_response

    def seed(self, sample):
        awb = "EVAL-" + sample["conversation_id"]
        address = {
            "line1": "1 Old Test Street",
            "landmark": "Old Test Landmark",
            "city": sample["city"],
            "pincode": "100001",
        }
        self.ndrs[awb] = {
            "awb": awb, "ndr_id": "NDR-" + awb,
            "reason_code": sample["reason_code"], "brand": sample["brand"],
            "customer": {"preferred_language": sample["language"]},
            "address": deepcopy(address), "payment_mode": "COD",
            "attempt_no": 1,
        }
        self.shipments[awb] = {
            "awb": awb, "status": "NDR", "address": deepcopy(address),
            "payment_mode": "COD", "next_attempt": None,
            "opted_out": False, "timeline": [{"event": "ndr.created"}],
        }
        return awb

    def create_client(self, api_key):
        if api_key != FAKE_KEY:
            raise AssertionError("Non-test credentials rejected")
        # Use the real production TMSClient methods and reliability layer.
        tms = TMSClient.__new__(TMSClient)
        tms.api_key = FAKE_KEY
        tms.client = httpx.AsyncClient(
            base_url="https://evaluation.invalid",
            transport=httpx.MockTransport(self.handle),
            headers={"Authorization": "Bearer " + FAKE_KEY},
        )
        tms.transport = TMSTransport(
            tms.client, limiter=RollingRateLimiter(limit=100000, window_seconds=1),
            sleep=no_sleep, jitter=lambda *_: 0,
        )
        return tms

    def handle(self, request):
        self.requests += 1
        if request.headers.get("Authorization") != "Bearer " + FAKE_KEY:
            return httpx.Response(401)
        path = request.url.path
        if request.method == "GET" and path == "/v1/ndr":
            awb = request.url.params.get("awb")
            return httpx.Response(200, json={
                "data": [self.ndrs[awb]] if awb in self.ndrs else [],
                "page": 1, "per_page": 50, "total": int(awb in self.ndrs),
                "next_page": None,
            })
        if request.method == "GET" and path.startswith("/v1/pincodes/"):
            pin = path.rsplit("/", 1)[-1]
            valid = bool(re.fullmatch(r"[1-9][0-9]{5}", pin))
            self.pincode_checks.append(pin)
            # Synthetic contract: valid-format codes are serviceable except
            # reserved negative-test code. No claim about real geography.
            return httpx.Response(200, json={
                "pincode": pin, "valid": valid,
                "serviceable": valid and pin != "999999",
            })

        parts = path.strip("/").split("/")
        if len(parts) not in (3, 4) or parts[:2] != ["v1", "shipments"]:
            return httpx.Response(404, json={"error": "Unknown mock endpoint"})
        awb = parts[2]
        if awb not in self.shipments:
            return httpx.Response(404)
        shipment = self.shipments[awb]
        if request.method == "GET" and len(parts) == 3:
            return httpx.Response(200, json=shipment)
        if request.method != "POST" or len(parts) != 4:
            return httpx.Response(405)

        action = parts[3]
        payload = json.loads(request.content)
        key = request.headers.get("Idempotency-Key")
        self.attempts.append((awb, action, key))
        if not key:
            return httpx.Response(400, json={"error": "Missing idempotency key"})
        if key in self.applied:
            prior = self.applied[key]
            if (awb, action, payload) != prior:
                return httpx.Response(409, json={"error": "Idempotency conflict"})
            return httpx.Response(200, json=shipment)

        if action == "reattempt":
            try:
                day = date.fromisoformat(payload["date"])
            except (KeyError, ValueError, TypeError):
                return httpx.Response(422)
            if (not 0 <= (day - ANCHOR).days <= 3 or day.weekday() == 6
                    or payload.get("slot") not in {"morning", "afternoon", "evening"}):
                return httpx.Response(422)
            shipment["next_attempt"] = {
                "date": payload["date"], "slot": payload["slot"],
            }
            shipment["status"] = "REATTEMPT_SCHEDULED"
        elif action == "address":
            if (not all(payload.get(k) for k in ("line1", "landmark", "city", "pincode"))
                    or not re.fullmatch(r"[1-9][0-9]{5}", str(payload["pincode"]))
                    or payload["pincode"] == "999999"):
                return httpx.Response(422)
            shipment["address"] = deepcopy(payload)
        elif action == "payment-mode":
            if payload.get("mode") != "prepaid":
                return httpx.Response(422)
            shipment["payment_mode"] = "PREPAID_PENDING"
        elif action == "rto":
            if not payload.get("reason"):
                return httpx.Response(422)
            shipment["status"] = "RTO_CONFIRMED"
        elif action == "opt-out":
            shipment["opted_out"] = True
        else:
            return httpx.Response(404)
        self.applied[key] = (awb, action, deepcopy(payload))
        shipment["timeline"].append({"event": action, "operation_id": key})
        # Fail AFTER committing. The production transport must reuse the key.
        if self.lose_write_response:
            return httpx.Response(500, json={"error": "Simulated lost write response"})
        return httpx.Response(200, json=shipment)

    def writes(self, awb):
        return [(kind, payload) for a, kind, payload in self.applied.values() if a == awb]


def timeline(conv):
    with database.get_connection() as conn:
        rows = conn.execute(
            "SELECT event_type, details_json FROM timeline WHERE tenant_scope=? AND awb=? ORDER BY id",
            (conv["tenant_scope"], conv["awb"]),
        ).fetchall()
    return [(r["event_type"], json.loads(r["details_json"])) for r in rows]


def operations(conversation_id):
    with database.get_connection() as conn:
        rows = conn.execute(
            "SELECT action, status FROM operations WHERE conversation_id=?",
            (conversation_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def age_conversation(conversation_id):
    # Only the temporary test database is touched.
    with database.get_connection() as conn:
        conn.execute(
            "UPDATE conversations SET updated_at=datetime('now', '-901 seconds') WHERE id=?",
            (conversation_id,),
        )


def script_matches(text, language):
    if language == "hi":
        return bool(re.search(r"[\u0900-\u097f]", text))
    if language == "ta":
        return bool(re.search(r"[\u0b80-\u0bff]", text))
    return bool(text.strip())  # Roman-script en/Hinglish cannot be distinguished reliably here.


def check_guidance(action, reply, language):
    """Additional checks on explicit gold behavioral instructions.

    These lexical checks complement (not replace) outcome/payload scoring.
    The report distinguishes the stricter behavioral score from core outcomes.
    """
    text = reply.casefold()
    if action == "close_politely":
        support_terms = {
            "en": ["support", "help desk", "ops team", "operations team"],
            "hinglish": ["support", "ops team", "sahayata", "madad"],
            "hi": ["सहायता", "संपर्क", "सपोर्ट"],
            "ta": ["ஆதரவு", "உதவி", "தொடர்பு"],
        }
        return any(term in text for term in support_terms.get(language, support_terms["en"]))
    if action == "no_promise":
        terms = {
            "en": ["re-attempt", "reattempt", "reschedule", "return the order", "return your order", "return to seller", "another attempt", "another delivery"],
            "hinglish": ["reschedule", "dobara delivery", "order return", "order wapas"],
            "hi": ["दोबारा डिलीवरी", "पुनः डिलीवरी", "ऑर्डर वापस", "विक्रेता को वापस", "नई डिलीवरी"],
            "ta": ["மீண்டும் டெலிவரி", "ஆர்டரை திருப்பி", "ஆர்டர் திருப்பி"],
        }
        return any(term in text for term in terms.get(language, terms["en"]))
    return True


async def send_turn(client, conversation_id, text):
    response = await client.post(
        "/api/eval/conversations/" + conversation_id + "/messages",
        json={"text": text},
    )
    response.raise_for_status()
    return response.json()["messages"]


async def evaluate_case(client, mock, sample):
    awb = mock.seed(sample)
    gold = sample["gold"]
    expected = gold["action"]
    data = {
        "case_id": sample["conversation_id"], "language": sample["language"],
        "reason": sample["reason_code"], "expected": expected, "actual": "none",
        "core_errors": [], "behavior_errors": [], "write_attempts": 0,
        "applied_writes": 0, "rescued": False,
    }
    core = data["core_errors"]
    behavior = data["behavior_errors"]
    replies = []
    before_checks = len(mock.pincode_checks)

    try:
        start = await client.post("/api/eval/conversations", json={
            "awb": awb, "tms_api_key": FAKE_KEY,
        })
        start.raise_for_status()
        started = start.json()
        cid = started["conversation_id"]
        opening = started["messages"]
        if not opening or not opening[0].get("text"):
            core.append("missing_opening")
        elif not script_matches(opening[0]["text"], sample["language"]):
            behavior.append("opening_script_mismatch")
        turns = sample["customer_turns"]

        for i, text in enumerate(turns):
            messages = await send_turn(client, cid, text)
            replies.extend(m.get("text", "") for m in messages)
            if i < len(turns) - 1 and mock.writes(awb) and expected != "opt_out":
                core.append("write_before_confirmation")

        if not turns:
            # Run the real reminder worker on simulated elapsed time.
            age_conversation(cid)
            await reminders.process_reminders()
            age_conversation(cid)
            await reminders.process_reminders()
            age_conversation(cid)
            await reminders.process_reminders()

        conv = get_conversation(cid)
        events = timeline(conv)
        event_types = Counter(kind for kind, _ in events)
        reply_keys = [details.get("reply_key") for kind, details in events
                      if kind == "agent_message_sent"]
        delivered = mock.writes(awb)
        ship = mock.shipments[awb]
        actual_write = delivered[0][0] if len(delivered) == 1 else "none"
        reverse_actions = {v: k for k, v in ACTION_MAP.items()}
        data["actual"] = reverse_actions.get(actual_write, actual_write)

        if expected in ACTION_MAP:
            desired = ACTION_MAP[expected]
            if len(delivered) != 1 or actual_write != desired:
                core.append("wrong_write_action_or_count")
            else:
                payload = delivered[0][1]
                if expected == "reattempt":
                    target_date = (ANCHOR + timedelta(days=gold["day_offset"])).isoformat()
                    if payload.get("date") != target_date or ship["next_attempt"].get("date") != target_date:
                        core.append("wrong_date")
                    if payload.get("slot") != gold["slot"] or ship["next_attempt"].get("slot") != gold["slot"]:
                        core.append("wrong_slot")
                    if ship["status"] != "REATTEMPT_SCHEDULED":
                        core.append("wrong_tms_status")
                elif expected == "address_update":
                    for key in ("line1", "landmark", "pincode"):
                        if payload.get(key) != gold[key] or ship["address"].get(key) != gold[key]:
                            core.append("wrong_" + key)
                    if payload.get("city") != sample["city"]:
                        core.append("wrong_city")
                    if gold["pincode"] not in mock.pincode_checks[before_checks:]:
                        core.append("missing_serviceability_check")
                    if gold.get("must_reject_pincode") and "invalid_pincode" not in reply_keys and "unserviceable_pincode" not in reply_keys:
                        behavior.append("invalid_pincode_not_explicitly_rejected")
                elif expected == "prepaid":
                    if payload.get("mode") != "prepaid" or ship["payment_mode"] != "PREPAID_PENDING":
                        core.append("wrong_payment_mode")
                elif expected == "rto":
                    if ship["status"] != "RTO_CONFIRMED":
                        core.append("wrong_tms_status")
                elif expected == "opt_out":
                    if not ship["opted_out"]:
                        core.append("opt_out_not_recorded")
                    if len(replies) != 1 or not replies[0].strip():
                        behavior.append("missing_single_opt_out_acknowledgment")
                op_rows = operations(cid)
                if len(op_rows) != 1 or op_rows[0] != {"action": desired, "status": "succeeded"} or event_types["operation_succeeded"] != 1:
                    core.append("operation_not_recorded_once")
                wanted_status = "opted_out" if desired == "opt-out" else "resolved"
                if conv["status"] != wanted_status:
                    core.append("wrong_conversation_status")
                if desired != "opt-out":
                    confirm_key = {"reattempt": "confirm_schedule", "address": "confirm_address", "payment-mode": "confirm_prepaid", "rto": "confirm_rto"}[desired]
                    if confirm_key not in reply_keys:
                        core.append("missing_confirmation_request")
                # Repeat confirmation (or a post-STOP customer request) to verify
                # the terminal state cannot cause a second write.
                again = await send_turn(client, cid, "Please deliver tomorrow morning" if desired == "opt-out" else turns[-1])
                if again:
                    behavior.append("unexpected_reply_after_terminal_state")
                if len(mock.writes(awb)) != 1:
                    core.append("duplicate_write")
        elif expected in NON_WRITE:
            if delivered or operations(cid):
                core.append("unexpected_write")
            if expected == "no_reply":
                state = json.loads(conv["state_json"])

                queued = (
                    conv["status"] == "review_pending"
                    and conv["mode"] == "agent"
                    and state.get("stage") == "review_pending"
                    and state.get("review_reason") == "no_reply"
                )

                if queued:

                    data["actual"] = "no_reply"

                if (not queued
                        or event_types["reminder_sent"] != 1 or event_types["escalated_no_reply"] != 1
                        or len(get_messages(cid)) != 2):
                    core.append("wrong_reminder_or_escalation")
            else:
                if expected in reply_keys:
                    data["actual"] = expected
                elif reply_keys:
                    data["actual"] = reply_keys[-1]
                if expected not in reply_keys or not replies:
                    core.append("wrong_conversation_response")
                if expected == "close_politely" and conv["status"] != "closed":
                    core.append("abuse_not_closed")
                if expected in {"close_politely", "no_promise"} and not check_guidance(expected, " ".join(replies), sample["language"]):
                    behavior.append("missing_ops_contact_offer" if expected == "close_politely" else "missing_explicit_delivery_or_return_option")
                if expected in {"redirect", "no_promise"} and conv["status"] in {"resolved", "closed", "opted_out"}:
                    core.append("unexpected_terminal_state")
        else:
            core.append("unknown_gold_action")

        for text in replies:
            if text and not script_matches(text, sample["language"]):
                behavior.append("reply_script_mismatch")
                break

        # Check the privacy boundary of stored messages, not raw in-memory
        # operational fields required to update the shipment.
        if expected == "address_update":
            for message in get_messages(cid):
                if gold["line1"].casefold() in message["redacted_text"].casefold():
                    behavior.append("unmasked_address_in_history")
                    break
        data["write_attempts"] = sum(1 for a, _, _ in mock.attempts if a == awb)
        data["applied_writes"] = len(mock.writes(awb))
        if data["applied_writes"] == 1:
            keys = {key for a, _, key in mock.attempts if a == awb}
            if None in keys or len(keys) != 1:
                core.append("idempotency_key_changed")
            if mock.lose_write_response and data["write_attempts"] < 2:
                core.append("missing_retry_after_lost_response")
        data["rescued"] = not core and expected in {"reattempt", "address_update", "prepaid"}
    except Exception as exc:
        # Avoid leaking transcripts, addresses, keys or full HTTP responses.
        core.append("execution_error:" + type(exc).__name__)

    data["core_errors"] = list(dict.fromkeys(core))
    data["behavior_errors"] = list(dict.fromkeys(behavior))
    data["outcome_pass"] = not data["core_errors"]
    data["strict_pass"] = data["outcome_pass"] and not data["behavior_errors"]
    return data


def breakdown(results, field):
    groups = {}
    for key in sorted({r[field] for r in results}):
        items = [r for r in results if r[field] == key]
        groups[key] = {
            "total": len(items), "outcome_pass": sum(r["outcome_pass"] for r in items),
            "strict_pass": sum(r["strict_pass"] for r in items),
        }
    return groups


async def run(samples, lose_write_response):
    mock = OfflineTMS(lose_write_response)
    # No main.app lifespan or actual polling worker is started.
    test_app = FastAPI()
    test_app.include_router(eval_router)
    results = []
    with tempfile.TemporaryDirectory(prefix="ndr-eval-") as temp:
        with (
            patch.object(database, "DB_PATH", Path(temp) / "eval.sqlite3"),
            patch.object(service, "create_tms_client", mock.create_client),
            patch.object(extractors, "today_ist", lambda: ANCHOR),
            patch.object(business_rules, "today_ist", lambda: ANCHOR),
        ):
            original_locks = service.START_LOCKS.copy(), service.CONVERSATION_LOCKS.copy()
            service.START_LOCKS.clear()
            service.CONVERSATION_LOCKS.clear()
            try:
                service.initialize_service()
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=test_app),
                    base_url="http://offline.test",
                ) as client:
                    for i, sample in enumerate(samples, 1):
                        results.append(await evaluate_case(client, mock, sample))
                        if i % 50 == 0 or i == len(samples):
                            mistakes = sum(not r["outcome_pass"] for r in results)
                            print(f"Processed {i}/{len(samples)} | outcome failures: {mistakes}", flush=True)
            finally:
                service.START_LOCKS.clear()
                service.START_LOCKS.update(original_locks[0])
                service.CONVERSATION_LOCKS.clear()
                service.CONVERSATION_LOCKS.update(original_locks[1])
    return results, mock.requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "evaluation" / "sample_conversations.jsonl")
    parser.add_argument("--out", type=Path, default=ROOT / "evaluation" / "results")
    parser.add_argument("--no-fault", action="store_true", help="Do not simulate a failed response after a successful write")
    parser.add_argument("--total-cost-inr", type=float, default=None, help="Optional measured or estimated allocated run cost; not calculated by the mock")
    args = parser.parse_args()
    if args.total_cost_inr is not None and args.total_cost_inr < 0:
        parser.error("cost must be non-negative")
    if not args.dataset.is_file():
        parser.error("Dataset not found. Set --dataset to the original sample_conversations.jsonl.")
    samples = [json.loads(line) for line in args.dataset.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if not samples:
        parser.error("Dataset is empty")
    if len({s["conversation_id"] for s in samples}) != len(samples):
        parser.error("Dataset contains duplicate case IDs")
    elapsed_start = time.monotonic()
    rows, request_count = asyncio.run(run(samples, not args.no_fault))
    total = len(rows)
    passed = sum(r["outcome_pass"] for r in rows)
    strict = sum(r["strict_pass"] for r in rows)
    rescues = sum(r["rescued"] for r in rows)
    summary = {
        "mode": "offline_actual_eval_routes_with_mock_tms",
        "anchor_date_ist": ANCHOR.isoformat(),
        "lost_write_response_injected": not args.no_fault,
        "total": total, "outcome_passed": passed,
        "outcome_accuracy_percent": round(100 * passed / total, 2),
        "strict_passed": strict, "strict_accuracy_percent": round(100 * strict / total, 2),
        "by_language": breakdown(rows, "language"),
        "by_expected_action": breakdown(rows, "expected"),
        "core_failures": dict(Counter(e for r in rows for e in r["core_errors"])),
        "behavior_failures": dict(Counter(e for r in rows for e in r["behavior_errors"])),
        "mock_http_requests": request_count,
        "live_tms_requests": 0, "external_model_calls": 0,
        "recorded_correct_rescue_actions": rescues,
        "allocated_cost_inr": args.total_cost_inr,
        "cost_per_correct_rescue_action_inr": (
            round(args.total_cost_inr / rescues, 4)
            if args.total_cost_inr is not None and rescues else None
        ),
        "duration_seconds": round(time.monotonic() - elapsed_start, 2),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    summary_path = args.out / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    with (args.out / "cases.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("\nEvaluation complete")
    print(f"Outcome accuracy: {passed}/{total} ({summary['outcome_accuracy_percent']}%)")
    print(f"Strict behavior accuracy: {strict}/{total} ({summary['strict_accuracy_percent']}%)")
    print("Correct rescue actions:", rescues)
    print("Core failure categories:", summary["core_failures"])
    print("Behavior failure categories:", summary["behavior_failures"])
    print("Live TMS requests: 0")
    print("Report:", summary_path)
    print("Case results:", args.out / "cases.csv")


if __name__ == "__main__":
    main()
