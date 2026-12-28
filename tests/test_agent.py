"""The agent loop, its record and its measurement, with a fake model."""

import json
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

import agent.loop
import eval.run
from agent.answer import ask as ask_record
from agent.loop import MAX_SQL_ERRORS, MAX_STEPS, MAX_TOTAL_TOKENS, REMINDER, run_agent
from tests.build_sample_db import build_sample_db

COUNT_SQL = "SELECT count(DISTINCT ilce) FROM tuketim"
ANSWER = {"status": "answer", "text": "4 ilçe var.", "sql": COUNT_SQL}


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


def call(name, args=None, id="t1"):
    return SimpleNamespace(type="tool_use", id=id, name=name, input=args or {})


def submit(id="t9"):
    return call("submit_answer", ANSWER, id)


def reply(*blocks, stop_reason="tool_use"):
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking"), *blocks],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
    )


class FakeClient:
    """Returns the given responses in order and keeps what each request held."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        # A copy: the loop goes on appending to the same list.
        self.calls.append(kwargs | {"messages": list(kwargs["messages"])})
        return self.replies.pop(0)


def ask(client, db_path):
    return run_agent(client, "Kaç ilçe var?", "system", db_path)


def test_tool_results_go_back_until_the_answer_is_submitted(db_path):
    first = reply(call("list_tables"))
    client = FakeClient(first, reply(call("run_sql", {"sql": COUNT_SQL})), reply(submit()))

    assert ask(client, db_path) == {"stop_reason": "submitted", "answer": ANSWER}
    assert client.calls[0]["output_config"] == {"effort": "medium"}

    _, assistant, results = client.calls[1]["messages"]
    # Sent back as received, thinking block included.
    assert assistant["content"] is first.content
    assert results["content"][0]["tool_use_id"] == "t1"
    assert "tuketim" in results["content"][0]["content"]
    assert '"rows": [[4]]' in client.calls[2]["messages"][-1]["content"][0]["content"]


def test_history_is_only_appended_to(db_path):
    client = FakeClient(reply(call("list_tables")), reply(call("list_tables")), reply(submit()))
    ask(client, db_path)
    for earlier, later in zip(client.calls, client.calls[1:]):
        assert later["messages"][: len(earlier["messages"])] == earlier["messages"]
        assert later["system"] == earlier["system"] and later["tools"] == earlier["tools"]


def test_several_calls_are_answered_in_one_message(db_path):
    client = FakeClient(
        reply(
            call("describe_table", {"table": "tuketim"}, "a"),
            call("describe_table", {"table": "yok"}, "b"),
        ),
        reply(submit()),
    )
    ask(client, db_path)

    results = client.calls[1]["messages"][-1]["content"]
    assert [result["tool_use_id"] for result in results] == ["a", "b"]
    assert [result["is_error"] for result in results] == [False, True]


def test_the_model_can_correct_broken_sql(db_path):
    client = FakeClient(
        reply(call("run_sql", {"sql": "SELECT yok FROM tuketim"})),
        reply(call("run_sql", {"sql": COUNT_SQL})),
        reply(submit()),
    )
    assert ask(client, db_path)["stop_reason"] == "submitted"

    broken = client.calls[1]["messages"][-1]["content"][0]
    assert broken["is_error"] and broken["content"].startswith("HATA: ")
    assert not client.calls[2]["messages"][-1]["content"][0]["is_error"]


def test_plain_text_is_reminded_once(db_path):
    client = FakeClient(reply(stop_reason="end_turn"), reply(submit()))
    assert ask(client, db_path)["stop_reason"] == "submitted"
    assert client.calls[1]["messages"][-1] == {"role": "user", "content": REMINDER}


def test_plain_text_twice_stops(db_path):
    client = FakeClient(reply(stop_reason="end_turn"), reply(stop_reason="end_turn"))
    assert ask(client, db_path) == {"stop_reason": "no_structured_answer", "answer": None}


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_unfinished_response_stops_and_runs_nothing(db_path, stop_reason):
    client = FakeClient(reply(submit(), stop_reason=stop_reason))
    assert ask(client, db_path) == {"stop_reason": stop_reason, "answer": None}


# The limits. Each fake model would go on for ever; the loop has to stop it.

BROKEN_SQL = "SELECT yok FROM tuketim"


def test_step_limit(db_path):
    client = FakeClient(*[reply(call("list_tables")) for _ in range(MAX_STEPS + 1)])
    assert ask(client, db_path) == {"stop_reason": "max_steps", "answer": None}
    assert len(client.calls) == MAX_STEPS


def test_time_limit(db_path, monkeypatch):
    now = [0]
    monkeypatch.setattr(agent.loop, "time", SimpleNamespace(monotonic=lambda: now[0]))

    class SlowClient(FakeClient):
        def create(self, **kwargs):
            now[0] += 25
            return super().create(**kwargs)

    client = SlowClient(*[reply(call("list_tables")) for _ in range(MAX_STEPS)])

    assert ask(client, db_path) == {"stop_reason": "time", "answer": None}
    # Started at 0, 25 and 50 seconds; at 75 no more.
    assert len(client.calls) == 3
    assert client.calls[0]["timeout"] == 60


def test_token_budget(db_path):
    expensive = reply(call("list_tables"))
    expensive.usage = SimpleNamespace(input_tokens=MAX_TOTAL_TOKENS, output_tokens=1)
    client = FakeClient(expensive, reply(submit()))

    assert ask(client, db_path) == {"stop_reason": "budget", "answer": None}
    assert len(client.calls) == 1


def test_sql_error_limit(db_path):
    client = FakeClient(*[reply(call("run_sql", {"sql": BROKEN_SQL})) for _ in range(MAX_STEPS)])
    assert ask(client, db_path) == {"stop_reason": "sql_errors", "answer": None}
    assert len(client.calls) == MAX_SQL_ERRORS


def test_rejected_sql_counts_as_an_error(db_path):
    hostile = ["DROP TABLE tuketim", "SELECT 1; SELECT 2", "SELECT * FROM read_csv('/etc/passwd')"]
    client = FakeClient(reply(*[call("run_sql", {"sql": sql}, sql) for sql in hostile]))
    assert ask(client, db_path)["stop_reason"] == "sql_errors"


def test_errors_of_other_tools_do_not_count(db_path):
    wrong = [reply(call("describe_table", {"table": "yok"})) for _ in range(MAX_SQL_ERRORS)]
    client = FakeClient(*wrong, reply(submit()))
    assert ask(client, db_path)["stop_reason"] == "submitted"


# The record of one question.


def record_of(db_path, *replies):
    return ask_record(FakeClient(*replies), "Kaç ilçe var?", "system", db_path)


def submitted(**answer):
    return reply(call("submit_answer", ANSWER | answer, "t9"))


def test_the_code_runs_the_submitted_sql(db_path):
    # The last query the model ran is a check query, not the answer.
    check = reply(call("run_sql", {"sql": "SELECT count(*) FROM tuketim"}))
    record = record_of(db_path, check, submitted())

    assert record["result"]["rows"] == [[4]]
    assert record["sql"] == COUNT_SQL and record["reason"] == ANSWER["text"]
    assert record["status"] == "answer" and record["failure"] is None
    assert record["stop_reason"] == "submitted"


def test_every_step_is_recorded(db_path):
    record = record_of(
        db_path,
        reply(call("run_sql", {"sql": BROKEN_SQL})),
        reply(call("run_sql", {"sql": COUNT_SQL})),
        submitted(),
    )
    assert [step["step"] for step in record["steps"]] == [1, 2, 3]
    calls = [step["calls"][0] for step in record["steps"]]
    assert [c["tool"] for c in calls] == ["run_sql", "run_sql", "submit_answer"]
    assert calls[0]["is_error"] and not calls[1]["is_error"]
    assert record["input_tokens"] == 3000 and record["output_tokens"] == 600
    assert record["cost_usd"] == pytest.approx(0.0006)


@pytest.mark.parametrize("sql", [None, "  ", BROKEN_SQL, "DROP TABLE tuketim"])
def test_unusable_final_sql_is_a_failure(db_path, sql):
    record = record_of(db_path, submitted(sql=sql))
    assert record["failure"] and record["result"] is None


def test_sql_of_a_refusal_to_answer_is_not_run(db_path):
    record = record_of(db_path, submitted(status="not_in_data"))
    assert record["sql"] is None and record["result"] is None and record["failure"] is None


def test_a_stopped_run_is_a_failure(db_path):
    record = record_of(db_path, reply(stop_reason="refusal"))
    assert record["failure"] == "stopped: refusal"
    assert record["status"] is None and record["input_tokens"] == 1000


def test_spent_tokens_are_known_after_an_api_error(db_path):
    class Failing(FakeClient):
        def create(self, **kwargs):
            if not self.replies:
                raise ConnectionError
            return super().create(**kwargs)

    steps = []
    with pytest.raises(ConnectionError):
        ask_record(Failing(reply(call("list_tables"))), "soru", "system", db_path, steps)
    assert [step["input_tokens"] for step in steps] == [1000]


# Measurement.

QUESTION = {
    "id": "dev-01",
    "category": "single_table",
    "question": "Kaç ilçe var?",
    "expected_status": "answer",
    "order_matters": False,
    "expected": {"columns": ["n"], "rows": [[4]]},
}


class FlakyClient(FakeClient):
    """An exception among the responses is raised instead."""

    def create(self, **kwargs):
        response = super().create(**kwargs)
        if isinstance(response, BaseException):
            raise response
        return response


def server_error():
    return anthropic.APIConnectionError(request=httpx2.Request("POST", "https://example.invalid"))


def measure(client, db_path, log):
    return eval.run.measure(client, [QUESTION], "system", db_path, log, repeats=1,
                            show=False, system="agent")


def test_agent_is_measured_like_the_single_call(db_path, tmp_path):
    client = FakeClient(reply(call("run_sql", {"sql": COUNT_SQL})), submitted())
    runs = measure(client, db_path, tmp_path / "log.jsonl")

    summary = eval.run.summarize("agent", "test", runs)
    assert summary["correct"]["mean"] == 1
    assert summary["runs"][0]["model_calls"] == 2
    assert summary["runs"][0]["stop_reasons"] == {"submitted": 1}
    # The result file is committed: it must not give away the test set.
    text = json.dumps(summary, ensure_ascii=False)
    assert "Kaç ilçe var?" not in text and "SELECT" not in text


def test_calls_before_an_api_error_are_counted(db_path, tmp_path, monkeypatch):
    monkeypatch.setattr(eval.run.time, "sleep", lambda seconds: None)
    client = FlakyClient(reply(call("list_tables")), server_error(), submitted())
    record = measure(client, db_path, tmp_path / "log.jsonl")[0][0]

    assert record["attempts"] == 2 and record["correct"]
    assert record["lost_cost_usd"] == pytest.approx(0.0002)
    # The new attempt starts over.
    assert len(client.calls[-1]["messages"]) == 1


@pytest.mark.parametrize("error", [ValueError("x"), KeyboardInterrupt()])
def test_an_aborted_question_leaves_its_cost_in_the_log(db_path, tmp_path, error):
    log = tmp_path / "log.jsonl"
    with pytest.raises(type(error)):
        measure(FlakyClient(reply(call("list_tables")), error), db_path, log)
    line = json.loads(log.read_text(encoding="utf-8"))
    assert line["aborted"] and line["lost_cost_usd"] == pytest.approx(0.0002)


def no_client(*args, **kwargs):
    raise AssertionError("the API client must not be created")


def test_nothing_runs_without_a_yes(db_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["run", "--system", "agent", "--dataset", "dev"])
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    monkeypatch.setattr(eval.run, "DB_PATH", db_path)
    monkeypatch.setattr(anthropic, "Anthropic", no_client)
    with pytest.raises(SystemExit, match="Nothing was run"):
        eval.run.main()
    assert "Estimated cost" in capsys.readouterr().out


@pytest.mark.parametrize("dataset, name", [("test", "agent_v2.json"), ("test_v2", "agent_v2_v2.json")])
def test_a_measured_agent_score_is_not_overwritten(tmp_path, monkeypatch, dataset, name):
    (tmp_path / name).write_text("{}")
    monkeypatch.setattr("sys.argv", ["run", "--system", "agent", "--dataset", dataset])
    monkeypatch.setattr(eval.run, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(anthropic, "Anthropic", no_client)
    with pytest.raises(SystemExit, match="frozen"):
        eval.run.main()
