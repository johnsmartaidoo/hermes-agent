"""Stripe webhook receiver for subscription lifecycle events."""
from __future__ import annotations

import logging
import os
import sqlite3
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
VALID_PLANS = {"free", "starter", "pro", "business"}

app = FastAPI(title="Syntrix Billing Webhook", docs_url=None, redoc_url=None)


def init_db():
    """Create the shared schema even when billing starts before the Discord bot."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=30) as con:
        con.execute("PRAGMA busy_timeout=30000")
        con.execute("""
            CREATE TABLE IF NOT EXISTS guilds (
                guild_id TEXT PRIMARY KEY,
                business_name TEXT NOT NULL DEFAULT 'Our Business',
                welcome_channel_id TEXT,
                welcome_message TEXT NOT NULL DEFAULT 'Welcome {mention} to {server}!',
                support_category_id TEXT,
                support_role_id TEXT,
                plan TEXT NOT NULL DEFAULT 'free',
                subscription_status TEXT NOT NULL DEFAULT 'inactive',
                stripe_customer_id TEXT,
                usage_month TEXT NOT NULL DEFAULT '',
                usage_count INTEGER NOT NULL DEFAULT 0
            )
        """)
        columns = {row[1] for row in con.execute("PRAGMA table_info(guilds)")}
        if "support_role_id" not in columns:
            con.execute("ALTER TABLE guilds ADD COLUMN support_role_id TEXT")


def update_subscription(guild_id: str, plan: str, status: str, customer_id: str | None):
    if plan not in VALID_PLANS:
        raise ValueError(f"Unsupported subscription plan: {plan}")
    init_db()
    with sqlite3.connect(DB_PATH, timeout=30) as con:
        con.execute("PRAGMA busy_timeout=30000")
        con.execute("INSERT OR IGNORE INTO guilds(guild_id) VALUES(?)", (guild_id,))
        con.execute(
            "UPDATE guilds SET plan=?,subscription_status=?,stripe_customer_id=? WHERE guild_id=?",
            (plan, status, customer_id, guild_id),
        )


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
        payment_status = obj.get("payment_status")
        # Do not grant paid access when Checkout completed but payment is still pending.
        if guild_id and plan in VALID_PLANS and payment_status in {"paid", "no_payment_required"}:
            update_subscription(str(guild_id), plan, "active", obj.get("customer"))
        elif guild_id:
            update_subscription(str(guild_id), "free", "pending", obj.get("customer"))
    elif event_type in {
        "customer.subscription.created", "customer.subscription.updated",
        "customer.subscription.deleted",
    }:
        metadata = obj.get("metadata") or {}
        guild_id = metadata.get("guild_id")
        requested_plan = metadata.get("plan", "free")
        subscription_status = obj.get("status", "canceled")
        is_entitled = subscription_status in {"active", "trialing"}
        plan = requested_plan if is_entitled and requested_plan in VALID_PLANS else "free"
        if event_type == "customer.subscription.deleted":
            plan, subscription_status = "free", "canceled"
        if guild_id:
            update_subscription(str(guild_id), plan, subscription_status, obj.get("customer"))
    else:
        log.info("Ignoring Stripe event type %s", event_type)
    return {"received": True}
