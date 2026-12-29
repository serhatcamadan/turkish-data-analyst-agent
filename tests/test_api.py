"""The web API, with a fake model."""

import json

import pytest
from fastapi.testclient import TestClient

import api.app
from tests.build_sample_db import build_sample_db
from tests.test_agent import COUNT_SQL, FakeClient, call, reply, submitted


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


@pytest.fixture(autouse=True)
def state_dir(tmp_path, monkeypatch):
    """Each test counts its questions in its own folder."""
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    return tmp_path


def site(db_path, *replies):
    model = FakeClient(*replies)
    return TestClient(api.app.create_app(model, db_path)), model


def post(web, question="Kaç ilçe var?"):
    return web.post("/ask", json={"question": question})


def test_answer_comes_with_table_sql_and_steps(db_path):
    web, _ = site(db_path, reply(call("run_sql", {"sql": COUNT_SQL})), submitted())
    body = post(web).json()

    assert body["status"] == "answer" and body["answer"] == "4 ilçe var."
    assert body["table"]["rows"] == [[4]] and body["sql"] == COUNT_SQL
    assert body["steps"] == [{"tool": "run_sql", "input": {"sql": COUNT_SQL}, "failed": False}]
    assert body["cost_usd"] > 0 and body["seconds"] >= 0


@pytest.mark.parametrize(
    "question, message",
    [("   ", api.app.EMPTY_QUESTION), ("a" * 301, api.app.LONG_QUESTION)],
)
def test_bad_questions_never_reach_the_model(db_path, question, message):
    web, model = site(db_path)
    response = post(web, question)
    assert response.status_code == 400 and response.json() == {"error": message}
    assert not model.calls


@pytest.mark.parametrize("body", [{}, {"question": 5}, []])
def test_a_malformed_request_gets_a_plain_message(db_path, body):
    web, _ = site(db_path)
    response = web.post("/ask", json=body)
    assert response.status_code == 400 and response.json() == {"error": api.app.BAD_REQUEST}


def test_a_failed_answer_shows_no_technical_detail(db_path):
    web, _ = site(db_path, submitted(sql="SELECT yok FROM tuketim"))
    body = post(web).json()

    assert body["answer"] == api.app.NO_ANSWER
    assert body["status"] is None and body["table"] is None and body["sql"] is None


def test_an_error_of_the_model_service_shows_no_technical_detail(db_path):
    class Broken(FakeClient):
        def create(self, **kwargs):
            raise RuntimeError("secret detail")

    web = TestClient(api.app.create_app(Broken(), db_path))
    response = post(web)
    assert response.status_code == 502 and response.json() == {"error": api.app.UNAVAILABLE}
    # The place is free again.
    assert post(web).status_code == 502


def test_too_many_questions_at_once_are_turned_away(db_path, monkeypatch):
    monkeypatch.setattr(api.app, "MAX_RUNNING", 0)
    web, model = site(db_path)
    assert post(web).status_code == 503 and not model.calls


def test_values_json_cannot_hold(db_path):
    web, _ = site(db_path, submitted(sql="SELECT 'nan'::DOUBLE AS a, 'inf'::DOUBLE AS b"))
    assert post(web).json()["table"]["rows"] == [["nan", "inf"]]


def test_health_and_no_documentation_pages(db_path):
    web, _ = site(db_path)
    assert web.get("/health").json() == {"status": "ok"}
    assert web.get("/docs").status_code == 404 and web.get("/openapi.json").status_code == 404


def test_a_missing_database_stops_the_start(tmp_path):
    with pytest.raises(RuntimeError, match="data.build_db"):
        api.app.create_app(FakeClient(), tmp_path / "yok.duckdb")


def test_the_page_and_its_files_are_served(db_path):
    web, _ = site(db_path)
    page = web.get("/")
    assert page.status_code == 200 and 'id="question"' in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    for name in ["app.js", "chart.js", "table.js", "format.js", "theme.js", "browse.js", "admin.js", "style.css", "logo.svg", "logo-32.png", "logo-180.png"]:
        assert web.get(f"/static/{name}").status_code == 200


@pytest.mark.parametrize("name", ["../app.py", "..%2fapp.py", "%2e%2e/limits.py"])
def test_only_the_static_folder_is_served(db_path, name):
    web, _ = site(db_path)
    assert web.get(f"/static/{name}").status_code == 404


def test_the_page_never_reads_text_as_html(db_path):
    scripts = list(api.app.STATIC_DIR.glob("*.js"))
    assert scripts
    for path in scripts:
        script = path.read_text(encoding="utf-8")
        for unsafe in ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("]:
            assert unsafe not in script, path.name


def test_the_page_has_nothing_the_policy_would_block(db_path):
    page = (api.app.STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert "<style" not in page and "style=" not in page and " onclick=" not in page
    assert page.count("<script") == page.count("<script src=")


def logged(state_dir):
    lines = (state_dir / "questions.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_a_question_is_logged_with_its_cost_but_no_address(db_path, state_dir):
    web, _ = site(db_path, submitted())
    post(web)

    (line,) = logged(state_dir)
    assert line["question"] == "Kaç ilçe var?" and line["sql"] == COUNT_SQL
    assert line["cost_usd"] > 0 and line["input_tokens"] > 0
    assert "result" not in line
    assert "testclient" not in json.dumps(line)  # the address of the test client


def test_the_calls_before_an_error_are_logged_as_spent(db_path, state_dir):
    # The model has no second reply, so the second call raises.
    web, _ = site(db_path, reply(call("run_sql", {"sql": COUNT_SQL})))
    assert post(web).status_code == 502

    (line,) = logged(state_dir)
    assert line["failure"].startswith("error: ") and line["cost_usd"] > 0


def test_an_answer_survives_a_log_that_cannot_be_written(db_path, monkeypatch):
    def full_disk(path, record):
        raise OSError("No space left on device")

    monkeypatch.setattr(api.app, "append_record", full_disk)
    web, _ = site(db_path, submitted())
    assert post(web).json()["status"] == "answer"
