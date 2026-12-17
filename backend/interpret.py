import re
from pathlib import Path

from app.interpreter import OllamaError, interpret

SAVED = Path(__file__).parent / "strategies"


def show(result):
    if result.status != "ready":
        print(f"\n[{result.status.replace('_', ' ')}]")
        for question in result.questions:
            print(f"- {question}")
        return
    print(f"\n{result.rules}")
    for line in result.assumptions:
        print(f"Assumed: {line}")
    for line in result.unstated:
        print(f"You did not type this number, please check: {line}")
    print("\nType y to approve, or describe what to change.")


def save(strategy):
    SAVED.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", strategy.name.lower()).strip("_")
    path = SAVED / f"{slug or 'strategy'}.json"
    path.write_text(strategy.model_dump_json(indent=2), encoding="utf-8")
    print(f"Saved. Run: python backtest.py strategies\\{path.name} RELIANCE")


def main():
    print("Describe your strategy (empty line to quit).")
    messages, result = [], None
    while text := input("\n> ").strip():
        if result and result.strategy and text.lower() in ("y", "yes"):
            save(result.strategy)
            return
        messages.append({"role": "user", "content": text})
        print("Thinking...")
        try:
            result = interpret(messages)
        except OllamaError as error:
            print(error)
            return
        messages.append({"role": "assistant", "content": result.reply})
        show(result)


if __name__ == "__main__":
    main()
