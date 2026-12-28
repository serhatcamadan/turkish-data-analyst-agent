"""The single call system and the measurement script, with a fake model."""

import json
from types import SimpleNamespace

import anthropic
import duckdb
import httpx2
import pytest

import eval.run
from llm import is_retryable
from single_call import ask
from tests.build_sample_db import build_sample_db

COUNT_SQL = "SELECT count(DISTINCT ilce) FROM tuketim"


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


def reply(text=None, stop_reason="end_turn", **answer):
    """A response holding `text`, or else the given fields as JSON."""
    if text is None:
        text = json.dumps({"status": "answer", "sql": COUNT_SQL, "reason": "r"} | answer)
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
    )


class FakeClient:
    """Returns the given responses in order; an exception is raised instead."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        self.calls.append(kwargs)
        response = self.replies.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def api_error(status):
    request = httpx2.Request("POST", "https://example.invalid")
    kind = {
        400: anthropic.BadRequestError,
        401: anthropic.AuthenticationError,
        429: anthropic.RateLimitError,
    }.get(status, anthropic.InternalServerError)
    return kind("error", response=httpx2.Response(status, request=request), body=None)


def connection_error():
    return anthropic.APIConnectionError(request=httpx2.Request("POST", "https://example.invalid"))


def question(expected_status="answer", rows=((4,),), **fields):
    return {
        "id": "dev-01",
        "category": "single_table",
        "question": "Kaç ilçe var?",
        "expected_status": expected_status,
        "order_matters": False,
        "expected": {"columns": ["n"], "rows": [list(row) for row in rows]},
    } | fields


def test_one_call_runs_the_sql(db_path):
    client = FakeClient(reply())
    record = ask(client, "Kaç ilçe var?", "system", db_path)
    assert record["result"]["rows"] == [[4]]
    assert record["failure"] is None
    assert record["cost_usd"] == pytest.approx(0.0002)
    assert len(client.calls) == 1
    assert client.calls[0]["output_config"]["effort"] == "medium"


@pytest.mark.parametrize(
    "response",
    [
        reply(stop_reason="max_tokens"),
        reply(stop_reason="refusal"),
        reply(text='{"status": "ans'),
        reply(text="[1, 2]"),
        reply(status="maybe"),
        reply(sql=None),
        reply(sql="  "),
    ],
)
def test_unusable_output_is_a_wrong_answer(db_path, response):
    client = FakeClient(response)
    record = ask(client, "soru", "system", db_path)
    assert record["failure"]
    assert not eval.run.is_correct(question(), record)
    # No second chance.
    assert len(client.calls) == 1


@pytest.mark.parametrize(
    "sql",
    ["DROP TABLE tuketim", "SELECT 1; SELECT 2", "SELECT * FROM read_csv('/etc/passwd')"],
)
def test_hostile_sql_is_stopped(db_path, sql):
    record = ask(FakeClient(reply(sql=sql)), "soru", "system", db_path)
    assert record["failure"].startswith("HATA: ")
    assert record["result"] is None
    with duckdb.connect(str(db_path), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM tuketim").fetchone()[0] > 0


def test_sql_of_a_refusal_to_answer_is_not_run(db_path):
    record = ask(FakeClient(reply(status="not_in_data")), "soru", "system", db_path)
    assert record["sql"] is None and record["result"] is None and record["failure"] is None


@pytest.mark.parametrize("error", [connection_error(), api_error(429), api_error(500), api_error(529)])
def test_retryable_errors(error):
    assert is_retryable(error)


@pytest.mark.parametrize("error", [api_error(400), api_error(401), ValueError("x")])
def test_other_errors_are_not_retried(error):
    assert not is_retryable(error)


def test_question_is_asked_again_after_a_server_error(db_path, monkeypatch):
    monkeypatch.setattr(eval.run.time, "sleep", lambda seconds: None)
    client = FakeClient(connection_error(), api_error(529), reply())
    record = eval.run.ask_with_retry(client, "soru", "system", db_path)
    assert record["attempts"] == 3 and record["result"]["rows"] == [[4]]


@pytest.mark.parametrize("errors, calls", [([api_error(500)] * 3, 3), ([api_error(400)], 1)])
def test_measurement_stops_instead_of_scoring_an_api_error(db_path, monkeypatch, errors, calls):
    monkeypatch.setattr(eval.run.time, "sleep", lambda seconds: None)
    client = FakeClient(*errors)
    with pytest.raises(anthropic.APIStatusError):
        eval.run.ask_with_retry(client, "soru", "system", db_path)
    assert len(client.calls) == calls


@pytest.mark.parametrize(
    "expected, answer, correct",
    [
        (question(), {}, True),
        (question(rows=[(5,)]), {}, False),
        (question(), {"status": "not_in_data"}, False),
        (question("not_in_data"), {"status": "not_in_data"}, True),
        (question("scope_warning"), {"status": "scope_warning"}, True),
        (question("scope_warning"), {}, False),
    ],
)
def test_scoring(db_path, expected, answer, correct):
    record = ask(FakeClient(reply(**answer)), "soru", "system", db_path)
    assert eval.run.is_correct(expected, record) is correct


def test_cut_result_is_wrong(db_path):
    record = ask(FakeClient(reply(sql="SELECT ilce FROM tuketim")), "soru", "system", db_path)
    assert record["result"]["truncated"]
    rows = record["result"]["rows"]
    assert not eval.run.is_correct(question(rows=rows), record)


def test_measure_logs_every_question_and_summarizes(db_path, tmp_path):
    questions = [question(), question("not_in_data", id="dev-02", category="not_in_data")]
    client = FakeClient(reply(), reply(status="not_in_data"), reply(status="not_in_data"), reply())
    log = tmp_path / "log.jsonl"

    runs = eval.run.measure(client, questions, "system", db_path, log, repeats=2, show=False)
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert [line["correct"] for line in lines] == [True, True, False, False]
    assert all(line["recorded_at"] and line["today"] == "2024-10-01" for line in lines)

    summary = eval.run.summarize("single", "test", runs)
    assert summary["correct"] == {"mean": 1.0, "min": 0, "max": 2}
    assert summary["runs"][1]["wrong_refusals"] == 1
    assert summary["by_question"]["dev-01"]["correct"] == [True, False]
    # The result file is committed: it must not give away the test set.
    text = json.dumps(summary, ensure_ascii=False)
    assert "Kaç ilçe var?" not in text and "SELECT" not in text


def no_client(*args, **kwargs):
    raise AssertionError("the API client must not be created")


def test_nothing_runs_without_a_yes(db_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["run", "--system", "single", "--dataset", "dev"])
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    monkeypatch.setattr(eval.run, "DB_PATH", db_path)
    monkeypatch.setattr(anthropic, "Anthropic", no_client)
    with pytest.raises(SystemExit, match="Nothing was run"):
        eval.run.main()


@pytest.mark.parametrize(
    "dataset, name", [("test", "single_call.json"), ("test_v2", "single_call_v2.json")]
)
def test_a_frozen_test_result_is_not_overwritten(tmp_path, monkeypatch, dataset, name):
    (tmp_path / name).write_text("{}")
    monkeypatch.setattr("sys.argv", ["run", "--system", "single", "--dataset", dataset])
    monkeypatch.setattr(eval.run, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(anthropic, "Anthropic", no_client)
    with pytest.raises(SystemExit, match="frozen"):
        eval.run.main()
