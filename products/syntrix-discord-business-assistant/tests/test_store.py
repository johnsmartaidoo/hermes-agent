"""Small smoke tests for tenant isolation and FAQ persistence."""
import importlib.util
from pathlib import Path

# Load bot module without running bot.run().
spec = importlib.util.spec_from_file_location("syntrix_bot", Path(__file__).parents[1] / "bot.py")
botmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(botmod)


def test_faqs_are_isolated_by_guild(monkeypatch, tmp_path):
    monkeypatch.setattr(botmod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(botmod, "DB_PATH", tmp_path / "test.sqlite3")
    botmod.init_db()
    botmod.add_faq(100, "Opening hours?", "9am-5pm")
    botmod.add_faq(200, "Opening hours?", "10am-6pm")
    assert botmod.get_faqs(100)[0]["answer"] == "9am-5pm"
    assert botmod.get_faqs(200)[0]["answer"] == "10am-6pm"


def test_plan_usage_defaults_to_free(monkeypatch, tmp_path):
    monkeypatch.setattr(botmod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(botmod, "DB_PATH", tmp_path / "test.sqlite3")
    botmod.init_db()
    used, limit, plan = botmod.usage_state(123)
    assert (used, limit, plan) == (0, 30, "free")
