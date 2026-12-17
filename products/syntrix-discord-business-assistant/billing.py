"""Stripe webhook receiver for subscription lifecycle events."""
from __future__ import annotations

import logging
import os
from pathlib import Path

import stripe
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request

load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("syntrix-billing")

DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DB_PATH = DATA_DIR / "syntrix.sqlite3"
stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

app = FastAPI(title="Syntrix Billing Webhook", docs_url=None, redoc_url=None)


def update_subscription(guild_id: str, plan: str, status: str, customer_id: str | None):
    import sqlite3
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            INSERT OR IGNORE INTO guilds(guild_id) VALUES(?)
        """, (guild_id,))
        con.execute("""
            UPDATE guilds SET plan=?, subscription_status=?, stripe_customer_id=?
            WHERE guild_id=?
        """, (plan, status, customer_id, guild_id))


@app.get("/health")
async def health():
    return {"status": "ok", "service": "syntrix-billing"}


@app.post("/stripe/webhook")
async def stripe_webhook(request: Request, stripe_signature: str | None = Header(default=None)):
    if not WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Billing webhook is not configured")
    if not stripe_signature:
        raise HTTPException(status_code=400, detail="Missing Stripe signature")
    payload = await request.body()
    try:
        event = stripe.Webhook.construct_event(payload, stripe_signature, WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError) as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook signature") from exc

    event_type = event["type"]
    obj = event["data"]["object"]
    if event_type == "checkout.session.completed":
        metadata = obj.get("metadata") or {}
        guild_id = metadata.get("guild_id") or obj.get("client_reference_id")
        plan = metadata.get("plan", "starter")
        if guild_id:
            update_subscription(str(guild_id), plan, "active", obj.get("customer"))
    elif event_type in {"customer.subscription.updated", "customer.subscription.deleted"}:
        metadata = obj.get("metadata") or {}
        guild_id = metadata.get("guild_id")
        plan = metadata.get("plan", "free")
        status = obj.get("status", "canceled")
        if event_type == "customer.subscription.deleted" or status in {"canceled", "unpaid", "incomplete_expired"}:
            plan, status = "free", "canceled"
        if guild_id:
            update_subscription(str(guild_id), plan, status, obj.get("customer"))
    else:
        log.info("Ignoring Stripe event type %s", event_type)
    return {"received": True}
