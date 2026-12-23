import os
import httpx

from app.config import settings
from app.integrations.transport import TMSTransport, collect_pages


class TMSClient:

    def __init__(self, api_key=None):

        self.api_key = api_key or os.getenv("TMS_API_KEY")

        if not self.api_key:
            raise ValueError("TMS API key is missing")

        self.client = httpx.AsyncClient(
            base_url=settings.tms_base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}"
            },
            timeout=15.0
        )

        self.transport = TMSTransport(self.client)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.client.aclose()

    async def get_ndr_page(self, page=1, status="open"):

        response = await self.transport.request(
            "GET",
            "/v1/ndr",
            params={
                "status": status,
                "page": page,
                "per_page": 50
            }
        )

        return response.json()

    async def get_all_ndrs(self, status="open"):

        async def fetch_page(cursor):

            result = await self.get_ndr_page(
                page=cursor or 1,
                status=status
            )

            return result["data"], result["next_page"]

        return await collect_pages(fetch_page)

    async def get_shipment(self, awb):

        response = await self.transport.request(
            "GET",
            f"/v1/shipments/{awb}"
        )

        return response.json()

    async def _write(self, awb, action, payload, operation_id):

        if not operation_id or not operation_id.strip():
            raise ValueError("Operation ID is required")

        response = await self.transport.request(
            "POST",
            f"/v1/shipments/{awb}/{action}",
            json=payload,
            headers={
                "Idempotency-Key": operation_id
            },
            replay_safe=True
        )

        return response.json() if response.content else {}

    async def reschedule(self, awb, date, slot, operation_id, note=""):

        return await self._write(
            awb,
            "reattempt",
            {
                "date": date,
                "slot": slot,
                "note": note
            },
            operation_id
        )

    async def update_address(
        self, awb, line1, landmark, city, pincode, operation_id
    ):

        return await self._write(
            awb,
            "address",
            {
                "line1": line1,
                "landmark": landmark,
                "city": city,
                "pincode": pincode
            },
            operation_id
        )

    async def switch_to_prepaid(self, awb, operation_id):

        return await self._write(
            awb,
            "payment-mode",
            {"mode": "prepaid"},
            operation_id
        )

    async def confirm_rto(self, awb, reason, operation_id):

        return await self._write(
            awb,
            "rto",
            {"reason": reason},
            operation_id
        )

    async def opt_out(self, awb, operation_id):

        return await self._write(
            awb,
            "opt-out",
            {},
            operation_id
        )

    async def check_pincode(self, pincode):

        response = await self.transport.request(
            "GET",
            f"/v1/pincodes/{pincode}"
        )

        return response.json()