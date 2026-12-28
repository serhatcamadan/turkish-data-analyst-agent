"""The question limits, with a made-up clock."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

import api.app
from api.limits import DAILY_USD, PER_ADDRESS, PER_DAY, Limits
from tests.build_sample_db import build_sample_db
from tests.test_agent import FakeClient, submitted


class Clock:
    now = 1_000_000.0

    def __call__(self):
        return self.now


def fill(limits, address, count):
    assert [limits.take(address) for _ in range(count)] == [None] * count


def test_one_address_has_an_hourly_limit(tmp_path):
    clock = Clock()
    limits = Limits(tmp_path / "l.sqlite", clock)
    fill(limits, "1.2.3.4", PER_ADDRESS)

    assert limits.take("1.2.3.4") == "address"
    assert limits.take("5.6.7.8") is None
    clock.now += 3601
    assert limits.take("1.2.3.4") is None


def test_all_addresses_share_a_daily_limit(tmp_path):
    clock = Clock()
    limits = Limits(tmp_path / "l.sqlite", clock)
    for number in range(PER_DAY):
        assert limits.take(f"10.0.0.{number}") is None

    assert limits.take("10.0.1.1") == "day"
    clock.now += 86_401
    assert limits.take("10.0.1.1") is None


def test_a_restart_keeps_the_daily_count(tmp_path):
    path = tmp_path / "l.sqlite"
    before = Limits(path, Clock())
    for number in range(PER_DAY):
        before.take(f"10.0.0.{number}")
    assert Limits(path, Clock()).take("10.0.1.1") == "day"


def test_the_day_has_a_limit_in_dollars(tmp_path):
    clock = Clock()
    path = tmp_path / "l.sqlite"
    limits = Limits(path, clock)
    limits.spend(DAILY_USD / 2)
    assert limits.take("1.2.3.4") is None

    limits.spend(DAILY_USD / 2)
    assert limits.take("5.6.7.8") == "day"
    assert Limits(path, clock).take("5.6.7.8") == "day"  # a restart keeps it
    clock.now += 86_401
    assert limits.take("5.6.7.8") is None


def test_a_refused_question_is_not_counted(tmp_path):
    clock = Clock()
    limits = Limits(tmp_path / "l.sqlite", clock)
    fill(limits, "1.2.3.4", PER_ADDRESS)
    for _ in range(PER_DAY):
        assert limits.take("1.2.3.4") == "address"
    assert limits.take("5.6.7.8") is None


def test_no_address_is_stored(tmp_path):
    path = tmp_path / "l.sqlite"
    Limits(path).take("203.0.113.77")
    assert b"203.0.113.77" not in path.read_bytes()
    with sqlite3.connect(path) as con:
        assert len(con.execute("SELECT address FROM questions").fetchone()[0]) == 64


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


def test_the_site_refuses_past_the_limit(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    model = FakeClient(*[submitted() for _ in range(PER_ADDRESS)])
    web = TestClient(api.app.create_app(model, db_path))
    for _ in range(PER_ADDRESS):
        assert web.post("/ask", json={"question": "Kaç ilçe var?"}).status_code == 200

    # A forwarding header from the visitor does not make a new address.
    response = web.post("/ask", json={"question": "Kaç ilçe var?"},
                        headers={"X-Forwarded-For": "9.9.9.9"})
    assert response.status_code == 429
    assert response.json() == {"error": api.app.LIMIT_MESSAGES["address"]}
    assert len(model.calls) == PER_ADDRESS


@pytest.mark.parametrize("replies", [[submitted()], []], ids=["answered", "failed"])
def test_the_cost_of_a_question_counts_towards_the_day(db_path, tmp_path, monkeypatch, replies):
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    spent = []
    monkeypatch.setattr(Limits, "spend", lambda self, usd: spent.append(usd))
    web = TestClient(api.app.create_app(FakeClient(*replies), db_path))
    web.post("/ask", json={"question": "Kaç ilçe var?"})

    # A call that raised before answering has no known cost.
    assert len(spent) == 1 and (spent[0] > 0) == bool(replies)
