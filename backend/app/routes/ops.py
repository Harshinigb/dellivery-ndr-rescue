import os
import json
import secrets

from datetime import datetime
from statistics import median

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query
)

from app.database import get_connection
from app.repository import scope_for_key
from app.brand_config import (
    BrandPolicy,
    get_policy,
    save_policy,
    list_brands
)


router = APIRouter(
    prefix="/api/ops",
    tags=["Operations"]
)


def require_ops(x_ops_token: str | None = Header(default=None)):

    expected = os.getenv("OPS_TOKEN")

    if (
        not expected
        or not x_ops_token
        or not secrets.compare_digest(x_ops_token, expected)
    ):

        raise HTTPException(
            status_code=401,
            detail="Unauthorized operations access"
        )

    api_key = os.getenv("TMS_API_KEY")

    if not api_key:

        raise HTTPException(
            status_code=503,
            detail="Operations tenant not configured"
        )

    return scope_for_key(api_key)


@router.get("/metrics")
def get_metrics(
    scope: str = Depends(require_ops)
):

    with get_connection() as conn:

        contacted_rows = conn.execute("""
            SELECT DISTINCT awb FROM timeline
            WHERE tenant_scope = ?
              AND event_type = 'customer_contacted'
        """, (scope,)).fetchall()

        conversations = conn.execute("""
            SELECT * FROM conversations
            WHERE tenant_scope = ?
        """, (scope,)).fetchall()

    contacted = {
        row["awb"] for row in contacted_rows
    }

    resolved = set()
    rescued = set()
    resolution_times = []

    status_counts = {}

    rescue_actions = {
        "reattempt",
        "address",
        "payment-mode"
    }

    for row in conversations:

        status = row["status"]

        status_counts[status] = (
            status_counts.get(status, 0) + 1
        )

        if status == "resolved":

            resolved.add(row["awb"])

            state = json.loads(row["state_json"])

            if state.get("completed_action") in rescue_actions:

                rescued.add(row["awb"])

            if row["resolved_at"]:

                start = datetime.fromisoformat(
                    row["created_at"]
                )

                end = datetime.fromisoformat(
                    row["resolved_at"]
                )

                minutes = (
                    end - start
                ).total_seconds() / 60

                resolution_times.append(
                    max(minutes, 0)
                )

    return {
        "contacted": len(contacted),
        "resolved": len(resolved),
        "rescued": len(rescued),

        "rescued_percent": round(
            len(rescued) / len(contacted) * 100
            if contacted else 0,
            2
        ),

        "median_resolution_minutes": round(
            median(resolution_times)
            if resolution_times else 0,
            2
        ),

        "total_conversations": len(conversations),
        "status_counts": status_counts
    }


@router.get("/shipments")
def get_shipments(
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    status: str | None = None,
    language: str | None = None,
    brand: str | None = None,
    reason: str | None = None,
    mode: str | None = None,
    search: str | None = None,
    scope: str = Depends(require_ops)
):

    conditions = ["s.tenant_scope = ?"]

    parameters = [scope]

    filters = {
        "c.status": status,
        "c.language": language,
        "s.brand": brand,
        "s.reason_code": reason,
        "c.mode": mode
    }

    for column, value in filters.items():

        if value:

            conditions.append(f"{column} = ?")

            parameters.append(value)

    if search:

        conditions.append(
            "(s.awb LIKE ? OR s.brand LIKE ?)"
        )

        parameters.extend([
            f"%{search}%",
            f"%{search}%"
        ])

    where_clause = " AND ".join(conditions)

    join_clause = """
        FROM shipments s

        JOIN conversations c
          ON s.tenant_scope = c.tenant_scope
         AND s.ndr_id = c.ndr_id
    """

    with get_connection() as conn:

        total = conn.execute(
            f"""
            SELECT COUNT(*) AS total
            {join_clause}
            WHERE {where_clause}
            """,
            parameters
        ).fetchone()["total"]

        rows = conn.execute(
            f"""
            SELECT
                s.awb,
                s.brand,
                s.reason_code,
                s.status AS shipment_status,
                c.id AS conversation_id,
                c.language,
                c.status,
                c.mode,
                c.reminder_sent,
                c.created_at,
                c.updated_at,
                c.resolved_at

            {join_clause}

            WHERE {where_clause}

            ORDER BY c.updated_at DESC, s.awb

            LIMIT ? OFFSET ?
            """,
            parameters + [
                limit,
                (page - 1) * limit
            ]
        ).fetchall()

    return {
        "data": [dict(row) for row in rows],
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": (
            total + limit - 1
        ) // limit
    }


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    scope: str = Depends(require_ops)
):

    with get_connection() as conn:

        conversation = conn.execute("""
            SELECT
                c.id,
                c.awb,
                c.language,
                c.status,
                c.mode,
                c.reminder_sent,
                c.created_at,
                c.updated_at,
                c.resolved_at,
                s.brand,
                s.reason_code,
                s.status AS shipment_status

            FROM conversations c

            JOIN shipments s
              ON c.tenant_scope = s.tenant_scope
             AND c.awb = s.awb

            WHERE c.id = ?
              AND c.tenant_scope = ?

        """, (
            conversation_id,
            scope
        )).fetchone()

        if not conversation:

            raise HTTPException(
                status_code=404,
                detail="Conversation not found"
            )

        messages = conn.execute("""
            SELECT
                id,
                sender,
                redacted_text AS text,
                created_at

            FROM messages

            WHERE conversation_id = ?

            ORDER BY id

        """, (conversation_id,)).fetchall()

        timeline = conn.execute("""
            SELECT
                id,
                event_type,
                details_json,
                created_at

            FROM timeline

            WHERE tenant_scope = ?
              AND awb = ?

            ORDER BY id

        """, (
            scope,
            conversation["awb"]
        )).fetchall()

    return {
        "conversation": dict(conversation),
        "messages": [
            dict(row) for row in messages
        ],
        "timeline": [
            {
                "id": row["id"],
                "event_type": row["event_type"],
                "details": json.loads(
                    row["details_json"]
                ),
                "created_at": row["created_at"]
            }
            for row in timeline
        ]
    }


@router.get("/brand-configs")
def get_brand_configs(
    scope: str = Depends(require_ops)
):

    return {
        "data": list_brands(scope)
    }


@router.get("/brand-configs/{brand}")
def get_brand_config(
    brand: str,
    scope: str = Depends(require_ops)
):

    return {
        "brand": brand,
        **get_policy(scope, brand).model_dump()
    }


@router.put("/brand-configs/{brand}")
async def put_brand_config(
    brand: str,
    policy: BrandPolicy,
    scope: str = Depends(require_ops)
):

    if not brand.strip() or len(brand) > 120:

        raise HTTPException(
            status_code=422,
            detail="Invalid brand"
        )

    save_policy(scope, brand, policy)

    return {
        "brand": brand,
        **policy.model_dump()
    }
