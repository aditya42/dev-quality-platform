import hmac
import json
import os

from fastapi import HTTPException, Request
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.models import Audit


def authorize(request: Request):
    route = request.scope["route"].path
    if route.endswith("/health"):
        return
    identities = json.loads(os.getenv("QUALITY_IDENTITIES") or "{}")
    if not identities and get_settings().demo_mode:
        if request.method == "DELETE" or route.endswith("/audit"):
            raise HTTPException(403, "Administrator credentials required")
        request.state.actor = "demo"
        return
    header = request.headers.get("authorization", "")
    matches = [(name, info["role"]) for name, info in identities.items()
               if len(info["token"]) >= 24 and hmac.compare_digest(
                   header.encode(), ("Bearer " + info["token"]).encode())]
    actor, role = matches[0] if len(matches) == 1 else ("anonymous", "")
    request.state.actor = actor
    admin = route.endswith("/audit") or request.method == "DELETE"
    read = request.method == "GET" or route.endswith("/impact/analyze")
    allowed = role == "admin" or (not admin and (role == "operator" or (role == "viewer" and read)))
    if not allowed or request.method != "GET" or admin:
        with SessionLocal() as db:
            db.add(Audit(actor=actor, action=("ALLOW " if allowed else "DENY ") + request.method,
                         target=route))
            db.commit()
    if not allowed:
        raise HTTPException(403 if role else 401, "Insufficient access")
