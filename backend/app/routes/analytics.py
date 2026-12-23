"""Read-only, tenant-scoped analytics for the operations dashboard."""

import json
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, Depends

from app.database import get_connection
from app.routes.ops import require_ops


router = APIRouter(
    prefix="/api/ops",
    tags=["Analytics"]
)

REPORT_PATH = (
    Path(__file__).resolve().parents[3]
    / "evaluation" / "results" / "summary.json"
)

RESCUE_ACTIONS = {
    "reattempt",
    "address",
    "payment-mode"
}

ACTIONS = (
    "reattempt",
    "address",
    "payment-mode",
    "rto",
    "opt-out"
)

LANGUAGES = ("en", "hinglish", "hi", "ta")

MODEL_STATUSES = (
    "classified",
    "unknown",
    "unavailable"
)


def percentage(numerator, denominator):

    return round(
        100 * numerator / denominator, 2
    ) if denominator else 0.0


def count_value(value):

    if type(value) is not int or value < 0:
        raise ValueError("Invalid count")

    return value


def read_evaluation():

    """Read aggregate results without exposing customer data."""

    try:

        report = json.loads(
            REPORT_PATH.read_text(
                encoding="utf-8-sig"
            )
        )

        if report["mode"] != (
            "offline_actual_eval_routes_with_mock_tms"
        ):
            raise ValueError("Unexpected evaluation mode")

        total = count_value(report["total"])

        passed = count_value(
            report["outcome_passed"]
        )

        strict = count_value(
            report["strict_passed"]
        )

        rescues = count_value(
            report["recorded_correct_rescue_actions"]
        )

        if not 0 <= strict <= passed <= total:
            raise ValueError("Inconsistent report")

        if rescues > passed:
            raise ValueError("Invalid rescue count")

        if (
            report["live_tms_requests"] != 0
            or report["external_model_calls"] != 0
        ):
            raise ValueError("Not an offline evaluation")

        languages = {}

        for lang in LANGUAGES:

            group = report["by_language"].get(lang)

            if group is None:
                continue

            n = count_value(group["total"])

            p = count_value(
                group["outcome_pass"]
            )

            s = count_value(
                group["strict_pass"]
            )

            if not 0 <= s <= p <= n:
                raise ValueError(
                    "Invalid language results"
                )

            languages[lang] = {
                "total": n,

                "outcome_accuracy_percent":
                    percentage(p, n),

                "strict_accuracy_percent":
                    percentage(s, n)
            }

        return {
            "available": True,

            "mode": "offline_mock_tms",

            "total": total,

            "outcome_passed": passed,

            "strict_passed": strict,

            "outcome_accuracy_percent":
                percentage(passed, total),

            "strict_accuracy_percent":
                percentage(strict, total),

            "correct_rescue_actions": rescues,

            "lost_write_response_injected":
                report.get(
                    "lost_write_response_injected"
                ) is True,

            "live_tms_requests": 0,

            "external_model_calls": 0,

            "by_language": languages
        }

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError
    ):

        return {"available": False}


@router.get("/analytics")
def get_analytics(
    scope: str = Depends(require_ops)
):

    # Read one consistent database snapshot.
    # No TMS or LLM requests are made.

    with get_connection() as conn:

        conn.execute("BEGIN")

        conversations = conn.execute("""
            SELECT
                id,
                awb,
                status,
                mode,
                language,
                reminder_sent

            FROM conversations

            WHERE tenant_scope = ?
        """, (scope,)).fetchall()

        replied = {
            row["awb"]

            for row in conn.execute("""
                SELECT DISTINCT c.awb

                FROM conversations c

                JOIN messages m
                    ON m.conversation_id = c.id

                WHERE c.tenant_scope = ?
                    AND m.sender = 'customer'
            """, (scope,))
        }

        operations = conn.execute("""
            SELECT
                c.awb,
                o.action,
                o.status

            FROM operations o

            JOIN conversations c
                ON c.id = o.conversation_id

            WHERE c.tenant_scope = ?
        """, (scope,)).fetchall()

        events = conn.execute("""
            SELECT
                awb,
                event_type,
                details_json

            FROM timeline

            WHERE tenant_scope = ?

            AND event_type IN (
                'customer_contacted',
                'human_takeover',
                'late_reply_recovered',
                'llm_fallback'
            )
        """, (scope,)).fetchall()

    contacted = set()

    handoffs = set()

    recovered = set()

    model_counts = Counter()

    prompt_tokens = 0
    completion_tokens = 0

    for event in events:

        kind = event["event_type"]

        if kind == "customer_contacted":

            contacted.add(event["awb"])

        elif kind == "human_takeover":

            handoffs.add(event["awb"])

        elif kind == "late_reply_recovered":

            recovered.add(event["awb"])

        elif kind == "llm_fallback":

            details = json.loads(
                event["details_json"]
            )

            status = details.get("status")

            if status in MODEL_STATUSES:
                model_counts[status] += 1

            prompt_tokens += count_value(
                details.get("prompt_tokens", 0)
            )

            completion_tokens += count_value(
                details.get("completion_tokens", 0)
            )

    successful_actions = Counter()

    operation_statuses = Counter()

    rescue_shipments = set()

    for operation in operations:

        operation_statuses[
            operation["status"]
        ] += 1

        if operation["status"] != "succeeded":
            continue

        action = operation["action"]

        if action in ACTIONS:

            successful_actions[action] += 1

        if action in RESCUE_ACTIONS:

            rescue_shipments.add(
                operation["awb"]
            )

    responded = contacted & replied

    rescued = contacted & rescue_shipments

    return {

        "source": "local_sandbox_operations",

        "live": {

            "contacted_shipments":
                len(contacted),

            "responded_shipments":
                len(responded),

            "response_rate_percent":
                percentage(
                    len(responded),
                    len(contacted)
                ),

            "rescue_action_shipments":
                len(rescued),

            "rescue_action_rate_percent":
                percentage(
                    len(rescued),
                    len(contacted)
                ),

            "conversation_statuses":
                dict(
                    Counter(
                        row["status"]
                        for row in conversations
                    )
                ),

            "languages":
                dict(
                    Counter(
                        row["language"]
                        for row in conversations
                    )
                ),

            "reminded_conversations":
                sum(
                    bool(row["reminder_sent"])
                    for row in conversations
                ),

            "human_takeover_shipments":
                len(handoffs),

            "late_reply_recovered_shipments":
                len(recovered),

            "current_human_conversations":
                sum(
                    row["mode"] == "human"
                    for row in conversations
                ),

            "successful_operations": {
                action: successful_actions[action]
                for action in ACTIONS
            },

            "operation_statuses":
                dict(operation_statuses)
        },

        "llm": {

            "recorded_fallback_attempts":
                sum(model_counts.values()),

            "classified":
                model_counts["classified"],

            "unknown":
                model_counts["unknown"],

            "unavailable":
                model_counts["unavailable"],

            "prompt_tokens":
                prompt_tokens,

            "completion_tokens":
                completion_tokens,

            "total_reported_tokens":
                prompt_tokens + completion_tokens
        },

        "business_impact": {

            "scenario_rescue_shipments":
                len(rescued),

            "rto_cost_low_inr": 150,

            "rto_cost_high_inr": 200,

            "potential_avoided_cost_low_inr":
                len(rescued) * 150,

            "potential_avoided_cost_high_inr":
                len(rescued) * 200,

            "actual_savings_inr": None,

            "assumption": (
                "Scenario only: every recorded rescue "
                "shipment avoids one RTO. Actual deliveries "
                "and savings are not verified."
            )
        },

        "offline_evaluation":
            read_evaluation()
    }