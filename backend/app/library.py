"""Saved strategies, their versions and past backtest runs."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.dsl import Strategy
from app.models import BacktestRun, SavedStrategy, StrategyVersion
from app.service import BacktestRequest, BacktestSettings, run

router = APIRouter()
Db = Annotated[Session, Depends(get_session)]


class Rename(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100)]


class NewStrategy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy: Strategy
    description: str | None = Field(default=None, max_length=5000)


def find(db: Session, model, row_id: int):
    row = db.get(model, row_id)
    if row is None:
        raise HTTPException(404, "Not found")
    return row


def new_version(number: int, strategy: Strategy) -> StrategyVersion:
    return StrategyVersion(
        number=number, definition=strategy.model_dump(mode="json"))


def shown(version: StrategyVersion) -> Strategy:
    """The version with the strategy's current name, so renames show up."""
    return Strategy.model_validate(
        {**version.definition, "name": version.strategy.name})


def version_view(version: StrategyVersion) -> dict:
    return {
        "id": version.id,
        "number": version.number,
        "created_at": version.created_at,
        "definition": version.definition,
        "rules": shown(version).describe(),
    }


def strategy_view(saved: SavedStrategy) -> dict:
    return {
        "id": saved.id,
        "name": saved.name,
        "description": saved.description,
        "versions": [version_view(v) for v in saved.versions],
    }


@router.post("/strategies", status_code=201)
def save_strategy(body: NewStrategy, db: Db):
    saved = SavedStrategy(
        name=body.strategy.name, description=body.description,
        versions=[new_version(1, body.strategy)])
    db.add(saved)
    db.commit()
    return strategy_view(saved)


@router.get("/strategies")
def list_strategies(db: Db):
    rows = db.scalars(select(SavedStrategy).order_by(SavedStrategy.id))
    return [{"id": s.id, "name": s.name, "versions": len(s.versions)}
            for s in rows]


@router.get("/strategies/{strategy_id}")
def get_strategy(strategy_id: int, db: Db):
    return strategy_view(find(db, SavedStrategy, strategy_id))


@router.patch("/strategies/{strategy_id}")
def rename_strategy(strategy_id: int, body: Rename, db: Db):
    saved = find(db, SavedStrategy, strategy_id)
    saved.name = body.name
    db.commit()
    return strategy_view(saved)


@router.delete("/strategies/{strategy_id}", status_code=204)
def delete_strategy(strategy_id: int, db: Db):
    """Removes the strategy with all its versions and saved results."""
    db.delete(find(db, SavedStrategy, strategy_id))
    db.commit()


@router.post("/strategies/{strategy_id}/versions", status_code=201)
def add_version(strategy_id: int, strategy: Strategy, db: Db):
    saved = find(db, SavedStrategy, strategy_id)
    strategy = strategy.model_copy(update={"name": saved.name})
    version = new_version(saved.versions[-1].number + 1, strategy)
    saved.versions.append(version)
    db.commit()
    return version_view(version)


@router.post("/versions/{version_id}/backtests", status_code=201)
def run_version(version_id: int, settings: BacktestSettings, db: Db):
    version = find(db, StrategyVersion, version_id)
    report = run(BacktestRequest(
        strategy=shown(version),
        **settings.model_dump()), with_candles=False)
    if not report["results"]:
        raise HTTPException(422, report["errors"])
    saved = BacktestRun(version_id=version.id, report=report,
                        config=settings.model_dump(mode="json"))
    db.add(saved)
    db.commit()
    return {"run_id": saved.id, **report}


@router.get("/versions/{version_id}/backtests")
def list_runs(version_id: int, db: Db):
    find(db, StrategyVersion, version_id)
    rows = db.scalars(select(BacktestRun)
                      .where(BacktestRun.version_id == version_id)
                      .order_by(BacktestRun.id))
    return [{
        "run_id": r.id,
        "created_at": r.created_at,
        "config": r.config,
        "returns": {x["symbol"]: x["performance"]["strategy"]["total_return"]
                    for x in r.report["results"]},
    } for r in rows]


@router.get("/backtests/{run_id}")
def get_run(run_id: int, db: Db):
    row = find(db, BacktestRun, run_id)
    return {"run_id": row.id, "version_id": row.version_id,
            "created_at": row.created_at, "config": row.config, **row.report}