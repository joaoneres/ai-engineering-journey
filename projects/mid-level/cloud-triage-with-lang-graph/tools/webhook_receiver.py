"""Local webhook receiver, for testing only (http is allowed just for this).

Checks the HMAC signature, drops repeated delivery ids and keeps what it
received in memory.

    GET  /received            what arrived (signature valid or not)
    POST /control?fail=N&status=503&retry_after=S
                              answer the next N deliveries with that status
    POST /reset               forget everything

Run: python tools/webhook_receiver.py   (port 8090; secret from WEBHOOK_HMAC_SECRET)
"""

import hashlib
import hmac
import json
import os
from typing import Any

from fastapi import FastAPI, Request, Response

SECRET = os.environ.get("WEBHOOK_HMAC_SECRET", "")
app = FastAPI(title="webhook-receiver")
state: dict[str, Any] = {"received": [], "seen": set(), "fail": 0, "status": 503, "retry_after": None}


@app.post("/webhook")
async def webhook(request: Request) -> Response:
    body = await request.body()
    timestamp = request.headers.get("x-cloud-triage-timestamp", "")
    expected = "sha256=" + hmac.new(SECRET.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    signature_ok = hmac.compare_digest(expected, request.headers.get("x-cloud-triage-signature", ""))
    delivery_id = request.headers.get("x-cloud-triage-delivery-id", "")
    if state["fail"] > 0:
        state["fail"] -= 1
        headers = {"Retry-After": str(state["retry_after"])} if state["retry_after"] else {}
        state["received"].append({"delivery_id": delivery_id, "answered": state["status"], "signature_ok": signature_ok})
        return Response(status_code=state["status"], headers=headers)
    if not signature_ok:
        state["received"].append({"delivery_id": delivery_id, "answered": 401, "signature_ok": False})
        return Response(status_code=401)
    duplicate = delivery_id in state["seen"]
    state["seen"].add(delivery_id)
    state["received"].append(
        {
            "delivery_id": delivery_id,
            "attempt": request.headers.get("x-cloud-triage-attempt"),
            "answered": 200,
            "signature_ok": True,
            "duplicate": duplicate,
            "payload": json.loads(body),
        }
    )
    return Response(status_code=200)


@app.get("/received")
async def received() -> list[dict[str, Any]]:
    return state["received"]


@app.post("/control")
async def control(fail: int = 0, status: int = 503, retry_after: int | None = None) -> dict[str, Any]:
    state.update(fail=fail, status=status, retry_after=retry_after)
    return {"fail": fail, "status": status, "retry_after": retry_after}


@app.post("/reset")
async def reset() -> dict[str, str]:
    state.update(received=[], seen=set(), fail=0, status=503, retry_after=None)
    return {"status": "reset"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8090")))
