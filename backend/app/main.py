from fastapi import FastAPI

from app.dsl import Strategy
from app.library import router
from app.service import BacktestRequest, run

app = FastAPI(title="intvest API", version="0.1.0")
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/strategies/validate")
def validate_strategy(strategy: Strategy):
    return {"rules": strategy.describe()}


@app.post("/backtests")
def create_backtest(request: BacktestRequest):
    return run(request)