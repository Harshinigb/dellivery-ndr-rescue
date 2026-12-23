import sys

from pathlib import Path

from fastapi import FastAPI, Response


root = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(root / "backend")
)

from app.voice_messages import render_twiml


app = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


@app.api_route("/twiml", methods=["GET", "POST"])
def voice_instructions(language: str = "en"):

    return Response(
        content=render_twiml(language),
        media_type="application/xml"
    )