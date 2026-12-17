import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import service
from app.db import get_session
from app.main import app
from app.models import Base

SAMPLE = Path(__file__).parent.parent / "examples" / "sample_strategy.json"
STRATEGY = json.loads(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture
def client(monkeypatch):
    """A throwaway in-memory database and fake prices for every test."""
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)

    def session():
        with Session(engine) as db:
            yield db

    def load(symbol, start):
        if symbol == "MISSING":
            raise ValueError("No data for MISSING.")
        days = pd.date_range(start, "2020-12-31", freq="B")
        return pd.DataFrame(100.0, index=days,
                            columns=["open", "high", "low", "close", "volume"])

    monkeypatch.setattr(service, "load_prices", load)
    app.dependency_overrides[get_session] = session
    yield TestClient(app)
    app.dependency_overrides.clear()


def save(client):
    return client.post("/strategies", json={"strategy": STRATEGY}).json()


def test_save_and_add_version(client):
    saved = save(client)
    changed = {**STRATEGY, "stop_loss_pct": 3}
    version = client.post(f"/strategies/{saved['id']}/versions", json=changed)
    assert version.json()["number"] == 2

    versions = client.get(f"/strategies/{saved['id']}").json()["versions"]
    assert [v["definition"]["stop_loss_pct"] for v in versions] == [5, 3]
    assert client.get("/strategies").json()[0]["versions"] == 2


def test_backtest_is_saved(client):
    version_id = save(client)["versions"][0]["id"]
    url = f"/versions/{version_id}/backtests"
    run_id = client.post(url, json={"symbols": ["TCS"]}).json()["run_id"]

    stored = client.get(f"/backtests/{run_id}").json()
    assert stored["results"][0]["symbol"] == "TCS"
    assert client.get(url).json()[0]["returns"] == {"TCS": 0.0}


def test_run_with_no_results_is_not_saved(client):
    version_id = save(client)["versions"][0]["id"]
    url = f"/versions/{version_id}/backtests"
    assert client.post(url, json={"symbols": ["MISSING"]}).status_code == 422
    assert client.get(url).json() == []

def test_unknown_ids(client):
    assert client.get("/strategies/99").status_code == 404
    assert client.get("/backtests/99").status_code == 404
    