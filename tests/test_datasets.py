"""Browsing the data: fixed queries, no model."""

import pytest
from fastapi.testclient import TestClient

import api.app
from api import datasets
from tests.build_sample_db import build_sample_db
from tests.test_agent import FakeClient


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    return build_sample_db(tmp_path_factory.mktemp("db") / "sample.duckdb")


@pytest.fixture
def web(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    return TestClient(api.app.create_app(FakeClient(), db_path))


def test_every_dataset_is_described_with_its_filters(web):
    body = web.get("/datasets").json()
    assert [d["name"] for d in body] == ["tuketim", "abone", "tarife", "uretim"]

    consumption, production = body[0], body[3]
    assert consumption["rows"] > 0 and consumption["years"] == [2024, 2023, 2022]
    # Turkish order: Ç comes before K.
    assert consumption["districts"] == ["ALİAĞA", "ÇİĞLİ", "KARŞIYAKA", "KONAK"]
    assert production["districts"] == []


def test_every_column_has_a_title(db_path):
    for name in datasets.DATASETS:
        with datasets.connect_readonly(db_path) as con:
            actual = [column[0] for column in con.execute(f"SELECT * FROM {name}").description]
        assert list(datasets.DATASETS[name]["columns"]) == actual


@pytest.mark.parametrize("name", list(datasets.DATASETS))
def test_every_dataset_can_be_read(web, name):
    body = web.get(f"/datasets/{name}").json()
    assert body["rows"] and len(body["rows"][0]) == len(body["columns"])


def test_filters_and_pages(web):
    body = web.get("/datasets/tuketim", params={"yil": 2023, "ilce": "ÇİĞLİ"}).json()
    assert body["total"] == 24 and body["pages"] == 1  # 12 months, water and wastewater
    assert {(row[0], row[2]) for row in body["rows"]} == {(2023, "ÇİĞLİ")}
    assert body["rows"][0][1] == 12  # newest first

    first = web.get("/datasets/tuketim").json()
    second = web.get("/datasets/tuketim", params={"page": 2}).json()
    assert len(first["rows"]) == datasets.PAGE_SIZE and first["rows"] != second["rows"]


def test_a_filter_value_is_never_read_as_sql(web):
    body = web.get("/datasets/tuketim", params={"ilce": "x' OR '1'='1"}).json()
    assert body["total"] == 0 and body["rows"] == []


@pytest.mark.parametrize("path, code", [
    ("/datasets/sqlite_master", 404),
    ("/datasets/tuketim%20UNION%20SELECT%201", 404),
    ("/datasets/tuketim?page=0", 400),
    ("/datasets/tuketim?page=1001", 400),
    ("/datasets/tuketim?yil=abc", 400),
])
def test_bad_requests_get_a_plain_message(web, path, code):
    response = web.get(path)
    assert response.status_code == code and set(response.json()) == {"error"}
