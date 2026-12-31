import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.compiler import compile_signals
from app.dsl import Strategy
from app.export import LANGUAGES, generate
from app.main import app

CLOSE = {"type": "price", "field": "close"}


def value(x):
    return {"type": "value", "value": x}


def cross(left, direction, right):
    return {"type": "crossover", "left": left, "direction": direction, "right": right}


def compare(left, operator, right):
    return {"type": "comparison", "left": left, "operator": operator, "right": right}


def group(operator, *conditions):
    return {"type": "group", "operator": operator, "conditions": list(conditions)}


def ind(kind, period):
    return {"type": kind, "period": period}


def macd(output, fast=12, slow=26, signal=9):
    return {"type": "macd", "fast": fast, "slow": slow, "signal": signal, "output": output}


STRATEGIES = {
    "sma_cross_with_rsi": {
        "entry": group("AND", cross(ind("sma", 20), "above", ind("sma", 50)),
                       compare(ind("rsi", 14), ">", value(50))),
        "exit": cross(ind("sma", 20), "below", ind("sma", 50)),
        "stop_loss_pct": 5,
    },
    "macd_and_atr": {
        "entry": group("AND", cross(macd("histogram"), "above", value(0)),
                       compare(ind("atr", 14), "<", value(30))),
        "exit": cross(macd("macd"), "below", macd("signal")),
    },
    "nested_groups_value_on_the_left": {
        "entry": group("OR",
                       group("AND", compare(value(100), "<", CLOSE),
                             compare(ind("ema", 9), ">=", ind("ema", 21))),
                       compare({"type": "price", "field": "volume"}, ">", value(1_000_000))),
        "exit": group("OR", compare(ind("rsi", 5), ">=", value(80)),
                      cross(CLOSE, "below", ind("sma", 10))),
    },
    "stop_loss_only": {
        "entry": compare(CLOSE, ">", ind("sma", 30)),
        "stop_loss_pct": 3.5,
    },
}


def strategy(name):
    return Strategy.model_validate({"version": 1, "name": name, **STRATEGIES[name]})


@pytest.fixture(scope="module")
def prices():
    rng = np.random.default_rng(7)
    days = pd.bdate_range("2021-01-01", periods=700)
    close = 100 + rng.normal(0, 1.5, 700).cumsum()
    open_ = close + rng.normal(0, 0.4, 700)
    return pd.DataFrame({
        "open": open_,
        "high": np.maximum(open_, close) + rng.uniform(0, 1, 700),
        "low": np.minimum(open_, close) - rng.uniform(0, 1, 700),
        "close": close,
        "volume": rng.integers(500_000, 1_500_000, 700).astype(float),
    }, index=pd.Index(days.strftime("%Y-%m-%d"), name="date"))


def expected(prices, name):
    signals = compile_signals(strategy(name), prices.reset_index(drop=True))
    index = prices.index
    return (sorted(index[signals["entry"].to_numpy()]),
            sorted(index[signals["exit"].to_numpy()]))


def reported(output):
    entries, exits = [], []
    for line in output.splitlines():
        kind, day = line.split()
        (entries if kind == "ENTRY" else exits).append(day)
    return sorted(entries), sorted(exits)


@pytest.mark.parametrize("name", STRATEGIES)
def test_python_code_gives_the_same_signals_as_the_backtester(prices, name):
    namespace = {}
    exec(compile(generate(strategy(name), "python")["code"], "export.py", "exec"), namespace)
    entry, exit_ = namespace["compute_signals"](
        *(prices[c].to_numpy() for c in ["open", "high", "low", "close", "volume"]))
    want_entry, want_exit = expected(prices, name)
    assert list(prices.index[entry]) == want_entry
    assert list(prices.index[exit_]) == want_exit
    assert want_entry  # the test is meaningless if nothing ever triggers


def run_exported(tmp_path, prices, name, language, command):
    exported = generate(strategy(name), language)
    (tmp_path / exported["filename"]).write_text(exported["code"], encoding="utf-8")
    prices.to_csv(tmp_path / "prices.csv")
    return exported, command(tmp_path, exported["filename"])


@pytest.mark.skipif(not shutil.which("rustc"), reason="Rust is not installed")
@pytest.mark.parametrize("name", STRATEGIES)
def test_rust_code_gives_the_same_signals(tmp_path, prices, name):
    def build_and_run(folder, file):
        stem = file[:-3]
        subprocess.run(["rustc", "-O", "--edition", "2021", "-o", stem, file],
                       cwd=folder, check=True, capture_output=True)
        return subprocess.run([str(folder / stem), "prices.csv"], cwd=folder,
                              check=True, capture_output=True, text=True).stdout
    _, output = run_exported(tmp_path, prices, name, "rust", build_and_run)
    assert reported(output) == expected(prices, name)


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
@pytest.mark.parametrize("name", STRATEGIES)
def test_javascript_code_gives_the_same_signals(tmp_path, prices, name):
    def run(folder, file):
        return subprocess.run(["node", file, "prices.csv"], cwd=folder, check=True,
                              capture_output=True, text=True).stdout
    _, output = run_exported(tmp_path, prices, name, "javascript", run)
    assert reported(output) == expected(prices, name)


@pytest.mark.skipif(not shutil.which("g++"), reason="g++ is not installed")
@pytest.mark.parametrize("name", STRATEGIES)
def test_cpp_code_gives_the_same_signals(tmp_path, prices, name):
    def build_and_run(folder, file):
        stem = file[:-4]
        subprocess.run(["g++", "-O2", "-std=c++17", "-Wall", "-Werror", "-o", stem, file],
                       cwd=folder, check=True, capture_output=True)
        return subprocess.run([str(folder / stem), "prices.csv"], cwd=folder,
                              check=True, capture_output=True, text=True).stdout
    _, output = run_exported(tmp_path, prices, name, "cpp", build_and_run)
    assert reported(output) == expected(prices, name)


@pytest.mark.skipif(not shutil.which("go"), reason="Go is not installed")
@pytest.mark.parametrize("name", STRATEGIES)
def test_go_code_gives_the_same_signals(tmp_path, prices, name):
    def run(folder, file):
        return subprocess.run(["go", "run", file, "prices.csv"], cwd=folder, check=True,
                              capture_output=True, text=True).stdout
    _, output = run_exported(tmp_path, prices, name, "go", run)
    assert reported(output) == expected(prices, name)


@pytest.mark.skipif(not shutil.which("javac"), reason="Java is not installed")
@pytest.mark.parametrize("name", STRATEGIES)
def test_java_code_gives_the_same_signals(tmp_path, prices, name):
    def build_and_run(folder, file):
        subprocess.run(["javac", file], cwd=folder, check=True, capture_output=True)
        return subprocess.run(["java", "-cp", str(folder), file[:-5], "prices.csv"],
                              cwd=folder, check=True, capture_output=True, text=True).stdout
    _, output = run_exported(tmp_path, prices, name, "java", build_and_run)
    assert reported(output) == expected(prices, name)


def test_python_file_runs_on_its_own(tmp_path, prices):
    def run(folder, file):
        return subprocess.run([sys.executable, file, "prices.csv"], cwd=folder, check=True,
                              capture_output=True, text=True).stdout
    _, output = run_exported(tmp_path, prices, "sma_cross_with_rsi", "python", run)
    assert reported(output) == expected(prices, "sma_cross_with_rsi")


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_hostile_name_cannot_inject_code(language):
    nasty = "x\nimport os\nos.system('rm -rf /')\u2028fn evil() {}"
    model = Strategy.model_validate({"version": 1, "name": nasty,
                                     **STRATEGIES["sma_cross_with_rsi"]})
    code = generate(model, language)["code"]
    prefix = "#" if language == "python" else "//"
    for line in code.splitlines():
        for payload in ("import os", "os.system", "fn evil() {}"):
            if payload in line:  # only ever inside a comment
                assert line.lstrip().startswith(prefix)
    assert "\u2028" not in code
    # The file name keeps only letters, digits and underscores.
    start = "StrategyXImportOs" if language == "java" else "strategy_x_import_os"
    assert generate(model, language)["filename"].startswith(start)


def test_stop_loss_and_rules_are_documented_in_the_header():
    code = generate(strategy("sma_cross_with_rsi"), "python")["code"]
    assert "5% below your buy price" in code
    assert "STOP_LOSS_PCT = 5.0" in code
    assert "SMA(20)[t] > SMA(50)[t]" in code
    assert "STOP_LOSS_PCT = None" in generate(strategy("macd_and_atr"), "python")["code"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_documents_stop_loss_and_the_entry_point(language):
    code = generate(strategy("sma_cross_with_rsi"), language)["code"]
    assert "5% below your buy price" in code
    assert "to use this inside your engine" in code.lower()
    assert "@@" not in code


def test_export_endpoint():
    client = TestClient(app)
    body = {"strategy": {"version": 1, "name": "My idea", **STRATEGIES["macd_and_atr"]},
            "language": "rust"}
    response = client.post("/export", json=body).json()
    assert response["filename"] == "strategy_my_idea.rs"
    assert "fn signals" in response["code"]
    assert client.post("/export", json={**body, "language": "cobol"}).status_code == 422
    for language in LANGUAGES:
        assert client.post("/export", json={**body, "language": language}).status_code == 200
    java = client.post("/export", json={**body, "language": "java"}).json()
    assert java["filename"] == "StrategyMyIdea.java"
    assert "public class StrategyMyIdea" in java["code"]
    
@pytest.mark.parametrize("language", LANGUAGES)
def test_a_short_strategy_says_so_in_every_language(language):
    short = Strategy.model_validate({"version": 1, "name": "fade", "direction": "short",
                                     **STRATEGIES["sma_cross_with_rsi"]})
    code = generate(short, language)["code"]
    assert "SHORT strategy" in code
    assert '"short"' in code                     # the DIRECTION constant
    assert "5% above your sale price" in code
    assert "@@" not in code
    long_code = generate(strategy("sma_cross_with_rsi"), language)["code"]
    assert '"long"' in long_code and "SHORT strategy" not in long_code