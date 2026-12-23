"""Privacy-focused security headers and HTTP logging."""

import logging

from fastapi import FastAPI, Request


def install_security_headers(app: FastAPI):

    # Prevent routine outbound HTTP logs from exposing
    # shipment identifiers and pincodes in request URLs.

    logging.getLogger("httpx").setLevel(
        logging.WARNING
    )

    logging.getLogger("httpcore").setLevel(
        logging.WARNING
    )

    @app.middleware("http")
    async def privacy_headers(
        request: Request,
        call_next
    ):

        response = await call_next(request)

        response.headers[
            "Referrer-Policy"
        ] = "no-referrer"

        response.headers[
            "X-Content-Type-Options"
        ] = "nosniff"

        response.headers[
            "X-Frame-Options"
        ] = "DENY"

        response.headers[
            "Permissions-Policy"
        ] = (
            "camera=(), "
            "microphone=(), "
            "geolocation=()"
        )

        if request.url.path.startswith("/api/"):

            response.headers[
                "Cache-Control"
            ] = "no-store"

            response.headers[
                "Pragma"
            ] = "no-cache"

        return response