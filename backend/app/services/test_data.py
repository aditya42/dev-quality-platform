from __future__ import annotations

import random
import string
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models.models import DataReservation


def _token(prefix: str, size: int = 8) -> str:
    suffix = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(size))
    return f"{prefix}-{suffix}"


def reserve_user(db: Session, domain: str, environment: str, ttl_minutes: int) -> DataReservation:
    resource_key = _token(f"{domain}-user")
    row = DataReservation(
        kind="USER",
        resource_key=resource_key,
        environment=environment,
        status="RESERVED",
        payload={"domain": domain, "username": f"{resource_key}@example.test"},
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def create_order(db: Session, environment: str, locale: str, sku: str, quantity: int) -> DataReservation:
    order_id = _token("ORD", 10).upper()
    row = DataReservation(
        kind="ORDER",
        resource_key=order_id,
        environment=environment,
        status="CREATED",
        payload={"orderId": order_id, "locale": locale, "sku": sku, "quantity": quantity},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
