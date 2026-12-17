"""Persistence, tenant-isolation, usage-reservation, and billing smoke tests."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


botmod = load_module("syntrix_bot", ROOT / "bot.py")
billingmod = load_module("syntrix_billing", ROOT / "billing.py")


@pytest.fixture
def bot_db(monkeypatch, tmp_path):
    monkeypatch.setattr(botmod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(botmod, "DB_PATH", tmp_path / "bot.sqlite3")
    botmod.init_db()
    return tmp_path / "bot.sqlite3"


def test_faqs_are_isolated_by_guild(bot_db):
    botmod.add_faq(100, "Opening hours?", "9am-5pm")
    botmod.add_faq(200, "Opening hours?", "10am-6pm")
    assert botmod.get_faqs(100)[0]["answer"] == "9am-5pm"
    assert botmod.get_faqs(200)[0]["answer"] == "10am-6pm"


def test_plan_usage_defaults_to_free(bot_db):
    assert botmod.usage_state(123) == (0, 30, "free")


def test_setup_updates_preserve_omitted_optional_settings(bot_db):
    botmod.set_guild_values(123, welcome_channel_id=456, support_category_id=789, support_role_id=321)
    botmod.set_guild_values(123, business_name="Acme")
    settings = botmod.get_guild(123)
    assert settings["business_name"] == "Acme"
    assert settings["welcome_channel_id"] == "456"
    assert settings["support_category_id"] == "789"
    assert settings["support_role_id"] == "321"


def test_usage_reservation_never_exceeds_free_plan_limit(bot_db):
    results = [botmod.reserve_usage(555) for _ in range(35)]
    assert sum(1 for result in results if result[0]) == 30
    assert sum(1 for result in results if not result[0]) == 5
    used, limit, plan = botmod.usage_state(555)
    assert (used, limit, plan) == (30, 30, "free")


def test_failed_ai_request_can_release_reserved_usage(bot_db):
    assert botmod.reserve_usage(556)[0] is True
    botmod.release_usage(556)
    assert botmod.usage_state(556) == (0, 30, "free")


def test_billing_service_initializes_database_without_bot_startup(monkeypatch, tmp_path):
    monkeypatch.setattr(billingmod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(billingmod, "DB_PATH", tmp_path / "billing.sqlite3")
    billingmod.init_db()
    billingmod.update_subscription("777", "pro", "active", "cus_test")
    import sqlite3
    with sqlite3.connect(billingmod.DB_PATH) as con:
        row = con.execute(
            "SELECT plan,subscription_status,stripe_customer_id FROM guilds WHERE guild_id='777'"
        ).fetchone()
    assert row == ("pro", "active", "cus_test")


def test_billing_rejects_unknown_plan(monkeypatch, tmp_path):
    monkeypatch.setattr(billingmod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(billingmod, "DB_PATH", tmp_path / "billing.sqlite3")
    with pytest.raises(ValueError):
        billingmod.update_subscription("888", "enterprise", "active", None)
