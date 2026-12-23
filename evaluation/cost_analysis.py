import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

RESULTS_DIR = ROOT / "evaluation" / "results"

SUMMARY_FILE = RESULTS_DIR / "summary.json"

COST_FILE = RESULTS_DIR / "cost_analysis.json"


def main():

    parser = argparse.ArgumentParser(
        description="Estimate Dellivery rescue operating costs"
    )

    parser.add_argument(
        "--hosting",
        type=float,
        required=True
    )

    parser.add_argument(
        "--daily-volume",
        type=int,
        required=True
    )

    parser.add_argument(
        "--human-hourly",
        type=float,
        required=True
    )

    parser.add_argument(
        "--human-minutes",
        type=float,
        required=True
    )

    parser.add_argument(
        "--channel-cost",
        type=float,
        default=0
    )

    parser.add_argument(
        "--model-cost",
        type=float,
        default=0
    )

    args = parser.parse_args()

    if not SUMMARY_FILE.exists():

        raise FileNotFoundError(
            "Run the outcome evaluation first."
        )

    if args.daily_volume <= 0:

        raise ValueError("Daily volume must be positive.")

    if min(
        args.hosting,
        args.human_hourly,
        args.human_minutes,
        args.channel_cost,
        args.model_cost
    ) < 0:

        raise ValueError("Costs cannot be negative.")

    summary = json.loads(
        SUMMARY_FILE.read_text(encoding="utf-8")
    )

    total = summary["total"]

    rescued = summary["recorded_correct_rescue_actions"]

    human_handoffs = (
        summary["by_expected_action"]
        .get("no_reply", {})
        .get("outcome_pass", 0)
    )

    monthly_volume = args.daily_volume * 30

    hosting_per_conversation = (
        args.hosting / monthly_volume
    )

    hosting_cost = (
        hosting_per_conversation * total
    )

    channel_cost = (
        args.channel_cost * total
    )

    model_cost = (
        args.model_cost * total
    )

    human_cost = (
        human_handoffs
        * args.human_minutes
        / 60
        * args.human_hourly
    )

    total_cost = (
        hosting_cost
        + channel_cost
        + model_cost
        + human_cost
    )

    cost_per_rescue = (
        total_cost / rescued
        if rescued > 0
        else None
    )

    report = {
        "currency": "INR",
        "measurement_type": "estimated_pilot_cost",
        "total_conversations": total,
        "correct_rescue_actions": rescued,
        "human_handoffs": human_handoffs,

        "assumptions": {
            "monthly_hosting_inr": args.hosting,
            "daily_volume": args.daily_volume,
            "days_per_month": 30,
            "human_hourly_inr": args.human_hourly,
            "human_minutes_per_handoff": args.human_minutes,
            "channel_cost_per_conversation_inr": args.channel_cost,
            "model_cost_per_conversation_inr": args.model_cost
        },

        "cost_breakdown_inr": {
            "hosting": round(hosting_cost, 2),
            "customer_channel": round(channel_cost, 2),
            "model": round(model_cost, 2),
            "human_assistance": round(human_cost, 2),
            "total": round(total_cost, 2)
        },

        "estimated_cost_per_rescue_action_inr": (
            round(cost_per_rescue, 2)
            if cost_per_rescue is not None
            else None
        ),

        "limitations": [
            "Costs are based on configurable assumptions.",
            "Rescue actions are not confirmed final deliveries.",
            "Human labor estimate includes no-reply handoffs only.",
            "Additional production expenses must be measured separately."
        ]
    }

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    COST_FILE.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\nDellivery NDR Rescue - Cost Analysis")
    print("----------------------------------")

    print("Total conversations:", total)
    print("Correct rescue actions:", rescued)
    print("Human handoffs:", human_handoffs)

    print(f"Hosting cost: INR {hosting_cost:.2f}")
    print(f"Channel cost: INR {channel_cost:.2f}")
    print(f"Model cost: INR {model_cost:.2f}")
    print(f"Human assistance cost: INR {human_cost:.2f}")
    print(f"Estimated total cost: INR {total_cost:.2f}")

    if cost_per_rescue is not None:

        print(
            "Estimated cost per rescue action: "
            f"INR {cost_per_rescue:.2f}"
        )

    else:

        print("Cost per rescue action: unavailable")

    print("Cost report:", COST_FILE)


if __name__ == "__main__":

    main()