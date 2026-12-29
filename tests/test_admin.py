"""The owner's log page."""

import pytest
from fastapi.testclient import TestClient

import api.app
from api.admin import MAX_WRONG
from api.limits import PER_ADDRESS
from tests.build_sample_db import build_sample_db
from tests.test_agent import FakeClient, submitted

PASSWORD = "a-long-test-password"
OWNER = ("owner", PASSWORD)


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


def site(db_path, tmp_path, monkeypatch, password=PASSWORD, replies=1):
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_PASSWORD", password)
    model = FakeClient(*[submitted() for _ in range(replies)])
    return TestClient(api.app.create_app(model, db_path))


@pytest.mark.parametrize("password", ["", "short"])
@pytest.mark.parametrize("path", ["/admin", "/admin/log"])
def test_without_a_real_password_there_is_no_page(db_path, tmp_path, monkeypatch, password, path):
    web = site(db_path, tmp_path, monkeypatch, password)
    assert web.get(path, auth=("owner", password)).status_code == 404


@pytest.mark.parametrize("path", ["/admin", "/admin/log"])
def test_only_the_password_opens_it(db_path, tmp_path, monkeypatch, path):
    web = site(db_path, tmp_path, monkeypatch)
    assert web.get(path).status_code == 401
    assert web.get(path, auth=("owner", "wrong")).status_code == 401
    assert web.get(path, headers={"Authorization": "Basic !!!"}).status_code == 401
    assert web.get(path, auth=OWNER).status_code == 200


def test_guessing_is_stopped(db_path, tmp_path, monkeypatch):
    web = site(db_path, tmp_path, monkeypatch)
    for _ in range(MAX_WRONG):
        assert web.get("/admin/log", auth=("owner", "guess")).status_code == 401
    # Even the right password now waits.
    assert web.get("/admin/log", auth=OWNER).status_code == 429


def test_answered_and_refused_questions_are_listed(db_path, tmp_path, monkeypatch):
    web = site(db_path, tmp_path, monkeypatch, replies=PER_ADDRESS)
    for number in range(PER_ADDRESS + 1):
        web.post("/ask", json={"question": f"Soru {number}"})

    body = web.get("/admin/log", auth=OWNER).json()
    assert body["total"] == PER_ADDRESS + 1 and body["day_cost_usd"] > 0
    newest, answered = body["records"][0], body["records"][1]
    assert newest["failure"] == "refused: address limit" and newest["question"] == f"Soru {PER_ADDRESS}"
    assert answered["status"] == "answer" and answered["reason"] and answered["sql"]
