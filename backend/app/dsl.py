"""The strategy format. Anything that does not fit these models is rejected."""
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

Period = Annotated[int, Field(ge=1, le=500)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Price(Model):
    type: Literal["price"]
    field: Literal["open", "high", "low", "close", "volume"]

    def text(self, day="t"):
        return f"{self.field.title()}[{day}]"


class Value(Model):
    type: Literal["value"]
    value: float

    def text(self, day="t"):
        return f"{self.value:g}"


class Indicator(Model):
    type: Literal["sma", "ema", "rsi", "atr"]
    period: Period

    def text(self, day="t"):
        return f"{self.type.upper()}({self.period})[{day}]"


class Macd(Model):
    type: Literal["macd"]
    fast: Period
    slow: Period
    signal: Period
    output: Literal["macd", "signal", "histogram"]

    @model_validator(mode="after")
    def check_periods(self):
        if self.fast >= self.slow:
            raise ValueError("MACD fast period must be smaller than slow")
        return self

    def text(self, day="t"):
        name = f"MACD({self.fast},{self.slow},{self.signal})"
        return f"{name}.{self.output}[{day}]"


Operand = Annotated[
    Union[Price, Value, Indicator, Macd], Field(discriminator="type")
]


def check_operands(left, right):
    """Rejects rules that could never mean anything."""
    if left.type == "value" and right.type == "value":
        raise ValueError("A condition cannot compare two fixed numbers")
    for item, other in ((left, right), (right, left)):
        if other.type != "value":
            continue
        if item.type in ("price", "sma", "ema", "atr") and other.value <= 0:
            raise ValueError(
                f"{item.text()} is always above zero, so comparing it with "
                f"{other.value:g} is meaningless. A percentage loss belongs "
                "only in stop_loss_pct.")
        if item.type == "rsi" and not 0 <= other.value <= 100:
            raise ValueError("RSI is always between 0 and 100")


class Comparison(Model):
    type: Literal["comparison"]
    left: Operand
    operator: Literal[">", "<", ">=", "<="]
    right: Operand

    @model_validator(mode="after")
    def check(self):
        check_operands(self.left, self.right)
        return self

    def text(self):
        return f"{self.left.text()} {self.operator} {self.right.text()}"


class Crossover(Model):
    type: Literal["crossover"]
    left: Operand
    direction: Literal["above", "below"]
    right: Operand

    @model_validator(mode="after")
    def check(self):
        check_operands(self.left, self.right)
        return self

    def text(self):
        now, before = (">", "<=") if self.direction == "above" else ("<", ">=")
        left, right = self.left, self.right
        return (
            f"({left.text()} {now} {right.text()} AND "
            f"{left.text('t-1')} {before} {right.text('t-1')})"
        )

class Group(Model):
    type: Literal["group"]
    operator: Literal["AND", "OR"]
    conditions: list["Condition"] = Field(min_length=2)

    def text(self):
        return "(" + f" {self.operator} ".join(
            c.text() for c in self.conditions
        ) + ")"


Condition = Annotated[
    Union[Comparison, Crossover, Group], Field(discriminator="type")
]
Group.model_rebuild()


class Strategy(Model):
    version: Literal[1]
    name: str = Field(min_length=1, max_length=100)
    entry: Condition
    exit: Condition | None = None
    stop_loss_pct: float | None = Field(default=None, gt=0, lt=100)
    # long: buy first, sell later. short: sell first, buy back later.
    direction: Literal["long", "short"] = "long"
    
    @model_validator(mode="after")
    def check_exit(self):
        if self.exit is None and self.stop_loss_pct is None:
            raise ValueError("A strategy needs an exit rule or a stop-loss")
        return self

    def describe(self) -> str:
        short = self.direction == "short"
        exit_text = self.exit.text() if self.exit else "none"
        stop = (
            f"{self.stop_loss_pct:g}% {'above' if short else 'below'} entry price"
            if self.stop_loss_pct else "none"
        )
        opening, closing = (("Sell short when: ", "Buy back when:   ") if short
                            else ("Buy when:  ", "Sell when: "))
        return (
            f"{self.name}\n{opening}{self.entry.text()}\n"
            f"{closing}{exit_text}\nStop-loss: {stop}"
        )