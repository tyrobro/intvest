"""Turns plain English into the strategy format using a local Ollama model.

The model only proposes rules. It never saves, runs or executes anything.
"""
import json
import os
import re
from typing import Annotated, Literal, Union

import httpx2
from pydantic import BaseModel, Field

from app.dsl import Comparison, Crossover, Model, Strategy

MODEL = os.environ.get("INTVEST_MODEL", "gemma4:12b")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")


class OllamaError(RuntimeError):
    pass


# A simpler shape than the full format (one level of nesting, no recursion),
# which is easier for a small model to fill in correctly.
class SubGroup(Model):
    type: Literal["group"]
    operator: Literal["AND", "OR"]
    conditions: list[Annotated[
        Union[Comparison, Crossover], Field(discriminator="type")
    ]] = Field(min_length=2)


class Rules(Model):
    operator: Literal["AND", "OR"]
    conditions: list[Annotated[
        Union[Comparison, Crossover, SubGroup], Field(discriminator="type")
    ]] = Field(min_length=1)


class Draft(Model):
    name: str
    direction: Literal["long" ,"short"]
    entry: Rules
    exit: Rules | None
    stop_loss_pct: float | None


class Reply(Model):
    status: Literal["ready", "needs_clarification", "unsupported"]
    questions: list[str]
    assumptions: list[str]
    draft: Draft | None


class Interpretation(BaseModel):
    status: str
    questions: list[str] = []
    assumptions: list[str] = []
    unstated: list[str] = []  # numbers in the rules that the user never typed
    strategy: Strategy | None = None
    rules: str | None = None
    reply: str = ""  # send back as the assistant turn when continuing


SYSTEM = """You translate a trader's idea into rules for a backtesting tool.
You are a translator, not an adviser: never suggest stocks, trades or
strategies, and never judge the idea. Reply only with JSON.

Scope: daily candles and one position at a time. A strategy is either long (buy
first, sell later) or short (sell short first, buy back later).
direction is "long" unless the idea says to short, sell short or profit from a
fall. For a short strategy, entry is when to sell short and exit is when to buy
back. A stop-loss on a short is the percent the price rises above the sale price.

Operands:
{"type":"price","field":"open|high|low|close|volume"}
{"type":"value","value":NUMBER}
{"type":"sma|ema|rsi|atr","period":INTEGER}   (sma, ema, rsi use the close)
{"type":"macd","fast":12,"slow":26,"signal":9,"output":"macd|signal|histogram"}
Conditions:
{"type":"comparison","left":OPERAND,"operator":">|<|>=|<=","right":OPERAND}
{"type":"crossover","left":OPERAND,"direction":"above|below","right":OPERAND}
Use crossover for "crosses" and comparison for "is above" or "is below".
entry and exit are {"operator":"AND|OR","conditions":[...]}. A condition may
be {"type":"group",...} to express brackets. stop_loss_pct is the percent
below the buy price, or null.

Choose the status:
"needs_clarification": a term has no exact definition (strong momentum,
oversold, high volume, breakout), or the entry or the exit is missing. Ask
short questions. You may list supported ways to measure the term, without
recommending one. draft is null.
"unsupported": the idea needs something not listed above, such as
intraday, options, a strategy that is long at some times and short at
others, take-profit, trailing stop, highest or lowest of
N days, average volume, Bollinger bands, candle patterns or company
fundamentals. Say what is unsupported in questions. Never swap in something
similar. draft is null.
"ready": every part can be written exactly.

Never add a condition or stop-loss the user did not ask for. If an indicator
has no parameters, use RSI 14, ATR 14 or MACD 12/26/9 and say so in
assumptions. Ignore stock names; the user chooses stocks separately.

A loss limit ("sell on a 5% loss", "stop-loss 5%") goes ONLY in
stop_loss_pct. Never also write it as a condition in exit. For example,
"sell when RSI is above 70 or on a 3% loss" means exit is only RSI above 70
and stop_loss_pct is 3.
"""


def ask_ollama(messages: list[dict]) -> str:
    try:
        response = httpx2.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": MODEL,
                "messages": messages,
                "format": Reply.model_json_schema(),
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "options": {"temperature": 0, "num_ctx": 8192},
            },
            timeout=600,
        )
        response.raise_for_status()
    except httpx2.HTTPStatusError as error:
        raise OllamaError(f"Ollama error: {error.response.text}") from error
    except httpx2.HTTPError as error:
        raise OllamaError(f"Could not reach Ollama: {error}") from error
    return response.json()["message"]["content"]


def _condition(rules: Rules) -> dict:
    if len(rules.conditions) == 1:
        return rules.conditions[0].model_dump()
    return {"type": "group", "operator": rules.operator,
            "conditions": [c.model_dump() for c in rules.conditions]}


def unstated_numbers(strategy: Strategy, text: str) -> list[str]:
    """Checked in code, so it does not depend on the model being honest."""
    stated = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)}
    labels = {
        "period": "{kind} period", "fast": "MACD fast period",
        "slow": "MACD slow period", "signal": "MACD signal period",
        "value": "Comparison level", "stop_loss_pct": "Stop-loss %",
    }
    found = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key in labels and value is not None:
                    if abs(float(value)) not in stated:
                        kind = str(node.get("type", "")).upper()
                        label = labels[key].format(kind=kind)
                        found.append(f"{label} = {value:g}")
                else:
                    walk(value)

    walk(strategy.model_dump())
    return list(dict.fromkeys(found))


def _build(content: str, user_text: str) -> Interpretation:
    reply = Reply.model_validate_json(content)
    if reply.status != "ready":
        return Interpretation(
            status=reply.status, reply=content,
            questions=reply.questions or ["Please describe the rule exactly."])

    draft = reply.draft
    if draft is None:
        raise ValueError("status is ready but draft is null")
    if draft.exit is None and draft.stop_loss_pct is None:
        return Interpretation(
            status="needs_clarification", reply=content,
            questions=["When should the position be sold?"])

    strategy = Strategy.model_validate({
        "version": 1,
        "name": draft.name[:100],
        "entry": _condition(draft.entry),
        "exit": _condition(draft.exit) if draft.exit else None,
        "stop_loss_pct": draft.stop_loss_pct,
        "direction": draft.direction,
    })
    return Interpretation(
        status="ready", reply=content, assumptions=reply.assumptions,
        strategy=strategy, rules=strategy.describe(),
        unstated=unstated_numbers(strategy, user_text))


def interpret(messages: list[dict], ask=None) -> Interpretation:
    ask = ask or ask_ollama
    user_text = " ".join(
        m["content"] for m in messages if m["role"] == "user")
    chat = [{"role": "system", "content": SYSTEM}, *messages]

    for _ in range(2):  # one retry if the model's reply is invalid
        content = ask(chat)
        try:
            return _build(content, user_text)
        except ValueError as error:
            chat += [
                {"role": "assistant", "content": content},
                {"role": "user",
                 "content": f"That reply was invalid: {error}. Correct it."},
            ]
    question = ("I could not turn that into valid rules. Please rephrase "
                "with exact indicators and numbers.")
    return Interpretation(status="needs_clarification", questions=[question],
                          reply=json.dumps({"questions": [question]}))