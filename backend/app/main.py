from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.dsl import Strategy
from app.export import generate
from app.interpreter import OllamaError, interpret
from app.instruments import classify
from app.library import router
from app.service import BacktestRequest, Symbol, run

app = FastAPI(title="intvest API", version="0.1.0")
app.include_router(router)

# The web page runs on another port, so the browser asks permission first.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]  # callers cannot set system prompts
    content: str = Field(min_length=1, max_length=5000)


class InterpretRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=20)


class ExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy: Strategy
    language: Literal["python", "rust", "javascript", "cpp", "go", "java"]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/interpret")
def interpret_idea(request: InterpretRequest):
    try:
        return interpret([m.model_dump() for m in request.messages])
    except OllamaError as error:
        raise HTTPException(503, str(error))


@app.get("/instruments/classify")
def describe_instruments(market: Literal["india", "global"],
                         symbols: str = Query(max_length=1000)):
    """What each symbol is, with default costs and tax rules for its asset class."""
    check = TypeAdapter(Symbol)
    names = [part for part in symbols.replace(" ", ",").split(",") if part][:50]
    try:
        names = [check.validate_python(name) for name in names]
    except ValueError:
        raise HTTPException(422, "A symbol has characters that are not allowed.")
    return [classify(name, market).describe() for name in names]


@app.post("/export")
def export_code(request: ExportRequest):
    return generate(request.strategy, request.language)


@app.post("/strategies/validate")
def validate_strategy(strategy: Strategy):
    return {"rules": strategy.describe()}


@app.post("/backtests")
def create_backtest(request: BacktestRequest):
    return run(request)