"""Porównanie odpowiedzi Ollamy na trzy rodzaje zmian w procesie zamówień."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import platform
from importlib.metadata import version

from src import experiment, guided
from src.change_score import assess
from src.change_task import ANSWER_SCHEMA, CONTEXTS, ALL_CONTEXTS, POLICIES, load_data, make_prompt


def trials(config, data):
    arms = [(context, policy) for policy in config["policies"] for context in config["contexts"]]
    for rep in range(config["reps"]):
        for index, case in enumerate(data["cases"]):
            if case["scaffold"] not in config["scaffolds"]:
                continue
            offset = (index + rep) % len(arms)
            for context, policy in arms[offset:] + arms[:offset]:
                yield case, context, policy, rep


def trial_key(case, context, policy, rep):
    return f"{case['id']}.{context}.{policy}.{rep}"


def prompt_for(data, case, context, policy):
    scaffold = next(s for s in data["scaffolds"] if s["id"] == case["scaffold"])
    spec = data["requests"][scaffold["id"]]
    if context == "graph_guided":
        prepared = guided.prepare(data["system"], scaffold, case["change"]["statement"], policy, data["procedures"][scaffold["id"]])
        return scaffold, guided.prompt(data["system"], prepared, spec["tickets"][case["kind"]])
    prompt = make_prompt(data["system"], scaffold, spec["rules"], spec["tickets"][case["kind"]],
                         case["change"]["statement"], context, policy)
    return scaffold, prompt


@contextmanager
def output_lock(out):
    out.mkdir(parents=True, exist_ok=True)
    fd = os.open(out, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise ValueError(f"Inny proces zapisuje w {out}") from e
        yield
    finally:
        os.close(fd)


def read_trials(out, config, data):
    records = {}
    expected = {trial_key(*trial) for trial in trials(config, data)}
    for path in sorted((out / "trials").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        key = trial_key({"id": record["case"]}, record["context"], record["policy"], record["rep"])
        if key != path.stem or key not in expected or key in records or "text" not in record["call"]:
            raise ValueError(f"Niezgodny rekord próby {path.name}")
        records[key] = record
    return records


def run(directory, out, scaffolds=None, reps=1, seed=17, backend=None, contexts=CONTEXTS):
    data = load_data(directory)
    if not contexts or set(contexts) - set(ALL_CONTEXTS) or len(set(contexts)) != len(contexts):
        raise ValueError("Niepoprawne warianty kontekstu")
    if "graph_guided" in contexts and "procedures" not in data:
        raise ValueError("Brak procedur dla graph_guided")
    all_scaffolds = {s["id"] for s in data["scaffolds"]}
    selected = sorted(all_scaffolds if scaffolds is None else set(scaffolds))
    if not selected or set(selected) - all_scaffolds or reps < 1:
        raise ValueError("Sprawdź ID scaffoldów i dodatnią liczbę powtórzeń")
    if seed < 0 or seed + reps - 1 >= 2**31:
        raise ValueError("Ziarna muszą mieścić się w zakresie 0..2147483647")
    if backend is None:
        from src import llm as backend
    config = {"schema_version": 1, "experiment_type": "orders_llm_revision",
              "scaffolds": selected, "contexts": list(contexts), "policies": list(POLICIES),
              "seed": seed, "reps": reps, "llm": backend.model_info(),
              "data": str(directory), "snapshot": "dataset_snapshot.json", "dataset_hash": experiment.digest(data),
              "source_hashes": experiment.source_hashes(),
              "runtime": {"python": platform.python_version(), "ollama": version("ollama"),
                          "matplotlib": version("matplotlib")}}
    config["fingerprint"] = experiment.digest({k: v for k, v in config.items() if k != "data"})
    out = Path(out)
    with output_lock(out):
        experiment.prepare(out, config, data)
        trial_dir = out / "trials"
        trial_dir.mkdir(exist_ok=True)
        existing = read_trials(out, config, data)
        for case, context, policy, rep in trials(config, data):
            key = trial_key(case, context, policy, rep)
            if key in existing:
                continue
            scaffold, prompt = prompt_for(data, case, context, policy)
            attempts = []
            if context == "graph_guided":
                prepared = guided.prepare(data["system"], scaffold, case["change"]["statement"], policy,
                                          data["procedures"][scaffold["id"]])
                attempts = guided.generate(data["system"], prepared,
                                           data["requests"][scaffold["id"]]["tickets"][case["kind"]],
                                           backend, seed + rep)
                call = attempts[-1]["call"]
            else:
                call = backend.chat(prompt, ANSWER_SCHEMA, seed=seed + rep)
            result = assess(data["system"], scaffold, case, policy, data["gold"][case["id"]],
                            data["fsm_gold"][case["id"]], call["text"], attempts[-1]["errors"] if attempts else ())
            record = {"case": case["id"], "scaffold": scaffold["id"], "kind": case["kind"],
                      "context": context, "policy": policy, "rep": rep, "seed": seed + rep,
                      "prompt": prompt, "call": call, "attempts": attempts, **result}
            temp = trial_dir / f"{key}.tmp"
            temp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
            temp.replace(trial_dir / f"{key}.json")
            outcome = "zgodny" if result["metrics"]["success"] else "błędny"
            print(f"{key} — wynik {outcome}", flush=True)
        from src.change_report import analyze
        analyze(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate")
    execute = sub.add_parser("run")
    preview = sub.add_parser("preview")
    for p in (check, execute, preview):
        p.add_argument("--data", default="data/orders_revision")
    execute.add_argument("--out", required=True, type=Path)
    execute.add_argument("--scaffolds", nargs="+", help="np. S01 S08, domyślnie wszystkie")
    execute.add_argument("--contexts", nargs="+", choices=ALL_CONTEXTS, default=ALL_CONTEXTS)
    execute.add_argument("--reps", type=int, default=1)
    execute.add_argument("--seed", type=int, default=17)
    preview.add_argument("--case", required=True)
    preview.add_argument("--context", choices=ALL_CONTEXTS, required=True)
    preview.add_argument("--policy", choices=POLICIES, required=True)
    report = sub.add_parser("analyze")
    report.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "run":
            run(args.data, args.out, args.scaffolds, args.reps, args.seed, contexts=args.contexts)
        elif args.command == "analyze":
            from src.change_report import analyze
            analyze(args.out)
        elif args.command == "preview":
            data = load_data(args.data)
            cases = {c["id"]: c for c in data["cases"]}
            if args.case not in cases:
                raise ValueError("Nieznany przypadek")
            print(prompt_for(data, cases[args.case], args.context, args.policy)[1])
        else:
            load_data(args.data)
            print("OK — 1 system, 10 scaffoldów, 30 ticketów, wzorce rewizji i FSM.")
    except (ValueError, KeyError, OSError, RuntimeError) as e:
        parser.exit(1, f"Błąd: {e}\n")


if __name__ == "__main__":
    main()
