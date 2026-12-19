"""Porównanie pełnych lub częściowych przebiegów na wspólnych zgłoszeniach."""
import argparse
import json
from pathlib import Path

from src import experiment
from src.change_pilot import read_trials
from src.change_score import expected_decision


def load(path):
    config = json.loads((path / "config.json").read_text())
    data = experiment.frozen_data(path, config)
    return config, data, list(read_trials(path, config, data).values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("guided", type=Path)
    args = parser.parse_args()
    base_config, base_data, base = load(args.baseline)
    config, data, records = load(args.guided)
    if base_config["llm"] != config["llm"] or any(
            base_data[k] != data[k] for k in ("system", "scaffolds", "cases", "gold", "fsm_gold", "requests")):
        raise ValueError("Przebiegi mają różne dane lub konfigurację modelu")

    def key(record):
        return record["case"], record["policy"], record["seed"]

    lines = ["# Porównanie graph_guided z poprzednim przebiegiem", "",
             f"Źródła: {args.baseline.name} i {args.guided.name}. Wspólne przypadki, polityki i ziarna.", "",
             "| Wariant bazowy | Pary | Bazowy sukces | Guided sukces | Tylko guided | Tylko bazowy |",
             "|---|---:|---:|---:|---:|---:|"]
    for context in base_config["contexts"]:
        old = {key(r): r for r in base if r["context"] == context}
        pairs = [(old[key(r)]["metrics"]["success"], r["metrics"]["success"])
                 for r in records if r["context"] == "graph_guided" and key(r) in old]
        lines.append(f"| {context} | {len(pairs)} | {sum(a for a, _ in pairs)} | "
                     f"{sum(b for _, b in pairs)} | {sum(b and not a for a, b in pairs)} | "
                     f"{sum(a and not b for a, b in pairs)} |")
    lines += ["", "| Oczekiwana decyzja | Sukces guided |",
              "|---|---:|"]
    for decision in ("apply", "pending", "escalate"):
        rows = [r for r in records if r["context"] == "graph_guided" and
                expected_decision(r["kind"], r["policy"]) == decision]
        lines.append(f"| {decision} | {sum(r['metrics']['success'] for r in rows)}/{len(rows)} |")
    lines += ["", "Graph_guided otrzymuje formalne efekty aktywnej procedury oraz ograniczenie liczby operacji. "
              "Porównanie mierzy poprawność wykonania takiej procedury przez model. Wynik pierwszej próby "
              "i koszt korekt są dostępne w raporcie przebiegu."]
    (args.guided / "comparison.md").write_text("\n".join(lines)+"\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
