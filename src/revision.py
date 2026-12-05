"""Dokładna rewizja małych grafów ograniczeń, bez LLM.

python -m src.revision validate data/orders_revision
python -m src.revision run --data data/orders_revision --out results/revision_01
python -m src.revision analyze results/revision_01
"""
import argparse
import copy
import itertools
import json
from pathlib import Path
import platform
from importlib.metadata import version

from src import experiment

VARIANTS = ("append_detect", "minimal_repair")
RELATIONS = {"requires", "excludes", "precedes"}


def fact_key(node, value=True):
    return f"fact:{node}:{str(value).lower()}"


def relation_key(kind, left, right):
    return f"{kind}:{left}:{right}"


def minimal_sets(sets):
    """Wszystkie zbiory minimalne względem inkluzji, w stałej kolejności."""
    result = []
    for subset in sorted(set(map(frozenset, sets)), key=lambda s: (len(s), sorted(s))):
        if not any(previous <= subset for previous in result):
            result.append(subset)
    return result


def project_relations(assumptions):
    return [{"id": a["id"], **a["statement"]} for a in assumptions
            if a["statement"]["type"] in RELATIONS]


def evaluate(assumptions):
    """Propagacja z wszystkimi minimalnymi uzasadnieniami, bez eksplozji logicznej.

    requires jest implikacją, excludes wykluczeniem współprawdziwości. Kolejność
    jest ścisła; opcjonalne `when` aktywuje precedes dopiero po wyprowadzeniu faktu.
    Brak faktu nie oznacza jego logicznego zaprzeczenia.
    """
    proofs = {}

    def add(key, support):
        previous = proofs.get(key, [])
        updated = minimal_sets(previous + [support])
        if previous == updated:
            return False
        proofs[key] = updated
        return True

    edges = project_relations(assumptions)
    for a in assumptions:
        statement = a["statement"]
        if statement["type"] == "fact":
            add(fact_key(statement["node"], statement["value"]), {a["id"]})
        elif statement["type"] == "requires":
            add(relation_key("requires", statement["from"], statement["to"]), {a["id"]})
        elif statement["type"] == "precedes" and not statement.get("when"):
            add(relation_key("precedes", statement["from"], statement["to"]), {a["id"]})

    changed = True
    while changed:
        changed = False
        for edge in edges:
            left, right = edge["from"], edge["to"]
            if edge["type"] == "requires":
                for support in list(proofs.get(fact_key(left), [])):
                    changed |= add(fact_key(right), support | {edge["id"]})
            elif edge["type"] == "excludes":
                for x, y in ((left, right), (right, left)):
                    for support in list(proofs.get(fact_key(x), [])):
                        changed |= add(fact_key(y, False), support | {edge["id"]})
            elif edge.get("when"):
                for support in list(proofs.get(fact_key(edge["when"]), [])):
                    changed |= add(relation_key("precedes", left, right), support | {edge["id"]})
        # Domknięcia relacji zachowują alternatywne ścieżki uzasadnienia.
        for kind in ("requires", "precedes"):
            paths = [(key.split(":")[1:], list(supports)) for key, supports in list(proofs.items())
                     if key.startswith(kind + ":")]
            for (x, y), first in paths:
                for (u, z), second in paths:
                    if y == u:
                        for a, b in itertools.product(first, second):
                            changed |= add(relation_key(kind, x, z), a | b)

    conflicts = {}
    for key, positive in proofs.items():
        if key.startswith("fact:") and key.endswith(":true"):
            node = key.split(":")[1]
            for a, b in itertools.product(positive, proofs.get(fact_key(node, False), [])):
                core = a | b
                conflicts.setdefault(("opposite_facts", core), set()).add(node)
        elif key.startswith("precedes:"):
            _, left, right = key.split(":")
            if left == right:
                for core in positive:
                    conflicts.setdefault(("ordering_cycle", core), set()).add(left)
    minimal = minimal_sets(core for _, core in conflicts)
    records = [{"kind": kind, "assumption_ids": sorted(core), "nodes": sorted(nodes)}
               for (kind, core), nodes in conflicts.items() if core in minimal]
    records.sort(key=lambda c: (c["assumption_ids"], c["kind"]))
    return {"consistent": not records, "conflicts": records,
            "conclusions": {key: [sorted(s) for s in supports] for key, supports in sorted(proofs.items())}}


def holds(query, evaluation):
    """Chroniony wniosek musi mieć dowód i nie może mieć dowiedzionego przeciwieństwa."""
    conclusions = evaluation["conclusions"]
    if query not in conclusions:
        return False
    kind, left, right = query.split(":")
    if kind == "fact":
        return fact_key(left, right != "true") not in conclusions
    if kind == "precedes":
        return relation_key(kind, right, left) not in conclusions
    return True


def find_repairs(assumptions):
    """Pełne przeszukiwanie rosnącego kosztu; zwraca wszystkie optima lub None."""
    required = [a for a in assumptions if a["status"] == "required"]
    if not evaluate(required)["consistent"]:
        return None
    inferred_ids = sorted(a["id"] for a in assumptions if a["status"] == "inferred")
    for cost in range(len(inferred_ids) + 1):
        solutions = []
        for removed in itertools.combinations(inferred_ids, cost):
            candidate = [a for a in assumptions if a["id"] not in removed]
            if evaluate(candidate)["consistent"]:
                solutions.append(list(removed))
        if solutions:
            return solutions
    raise AssertionError("Usunięcie wszystkich hipotez musi pozostawić sprawdzone wymagania")


def scaffold_state(assumptions):
    return {"A": copy.deepcopy(assumptions), "R": project_relations(assumptions), "D": evaluate(assumptions)}


def update(scaffold, change, variant):
    if variant not in VARIANTS:
        raise ValueError(f"Nieznany wariant: {variant}")
    base = scaffold["assumptions"]
    if change.get("status") != "required" or change.get("statement", {}).get("type") != "fact":
        raise ValueError("Nowa zmiana musi być chronionym wymaganym faktem")
    if any(a["id"] == change["id"] for a in base):
        raise ValueError("Nowa zmiana wymaga nieużywanego ID")
    before = base + [change]
    initial = evaluate(before)
    hard_consistent = evaluate([a for a in before if a["status"] == "required"])["consistent"]
    conflict_kind = "compatible" if initial["consistent"] else "inferred" if hard_consistent else "required"
    repairs = None
    removed = []
    if initial["consistent"]:
        repairs, status = [[]], "APPLIED"
    elif not hard_consistent:
        status = "REQUIREMENT_CONFLICT"
    elif variant == "append_detect":
        status = "CONFLICT_PENDING"
    else:
        repairs = find_repairs(before)
        removed = repairs[0]
        status = "REPAIRED"
    after = [a for a in before if a["id"] not in removed]
    accepted = status in ("APPLIED", "REPAIRED")
    return {"status": status, "detected_kind": conflict_kind, "change_accepted": accepted,
            "removed": removed, "optimal_repairs": repairs,
            "repair_cost": len(removed) if accepted else None,
            "candidate_before": scaffold_state(before), "candidate_after": scaffold_state(after),
            "approved": scaffold_state(after if accepted else base)}


def score(scaffold, case, gold, result):
    base = scaffold_state(scaffold["assumptions"])
    before, after, approved = result["candidate_before"], result["candidate_after"], result["approved"]
    expected_conflict = gold["expected_kind"] != "compatible"
    cores = sorted({tuple(c["assumption_ids"]) for c in before["D"]["conflicts"]})
    expected_cores = sorted(tuple(sorted(c)) for c in gold["conflict_cores"])
    queries = gold["unaffected_queries"]
    preserved = sum(holds(q, after["D"]) for q in queries)
    approved_preserved = sum(holds(q, approved["D"]) for q in queries)
    protected = {a["id"]: a for a in scaffold["assumptions"] if a["status"] == "required"}
    active = {a["id"]: a for a in after["A"]}
    approved_active = {a["id"]: a for a in approved["A"]}
    requirements_preserved = all(active.get(k) == v and approved_active.get(k) == v for k, v in protected.items())
    new_fact_preserved = active.get(case["change"]["id"]) == case["change"]
    accepted_change_present = approved_active.get(case["change"]["id"]) == case["change"]
    expected_repairs = gold["optimal_repairs"]
    if expected_repairs is not None:
        optimal = (result["change_accepted"] and sorted(result["removed"]) in expected_repairs
                   and after["D"]["consistent"] and approved["D"]["consistent"]
                   and requirements_preserved and new_fact_preserved and accepted_change_present)
    else:
        optimal = (result["status"] == "REQUIREMENT_CONFLICT" and not result["change_accepted"]
                   and approved["A"] == scaffold["assumptions"] and not before["D"]["consistent"])

    delta_cost = (result["repair_cost"] - gold["minimum_cost"]
                  if result["repair_cost"] is not None and gold["minimum_cost"] is not None else None)
    def edges(state):
        return {json.dumps(r, sort_keys=True) for r in state["R"]}
    metrics = {
        "detection_correct": (not before["D"]["consistent"]) == expected_conflict,
        "classification_correct": result["detected_kind"] == gold["expected_kind"],
        "localization_correct": cores == expected_cores,
        "candidate_consistent_before": before["D"]["consistent"],
        "candidate_consistent_after": after["D"]["consistent"],
        "approved_consistent": approved["D"]["consistent"],
        "change_accepted": result["change_accepted"],
        "requirements_preserved": requirements_preserved,
        "new_fact_preserved": new_fact_preserved,
        "accepted_change_present": accepted_change_present,
        "unaffected_preserved": preserved, "unaffected_total": len(queries),
        "unaffected_preservation": preserved / len(queries),
        "approved_unaffected_preservation": approved_preserved / len(queries),
        "removed_existing": len(result["removed"]), "repair_cost": result["repair_cost"],
        "minimum_cost": gold["minimum_cost"], "optimality_gap": delta_cost,
        "gold_outcome_correct": optimal,
        "changed_relations": len(edges(base) ^ edges(after)),
        "changed_conclusions": len(set(base["D"]["conclusions"]) ^ set(after["D"]["conclusions"])),
    }
    # Weryfikacja obejmuje cały zbiór optimów, a nie tylko wybraną naprawę.
    metrics["all_optima_correct"] = (result["optimal_repairs"] == expected_repairs
                                    if result["status"] != "CONFLICT_PENDING" else None)
    return metrics


def load_snapshot(out):
    out = Path(out)
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    if config.get("experiment_type") != "scaffold_revision":
        raise ValueError("To nie jest przebieg rewizji scaffoldów")
    return config, experiment.frozen_data(out, config)


def run(data, out):
    from src.revision_data import load_dataset, validate
    snapshot = load_dataset(data)
    validate(snapshot)
    config = {"schema_version": 1, "experiment_type": "scaffold_revision", "data": str(data),
              "variants": list(VARIANTS), "snapshot": "dataset_snapshot.json",
              "dataset_hash": experiment.digest(snapshot), "source_hashes": experiment.source_hashes(),
              "runtime": {"python": platform.python_version(), "matplotlib": version("matplotlib")}}
    config["fingerprint"] = experiment.digest({k: v for k, v in config.items() if k != "data"})
    out = Path(out)
    experiment.prepare(out, config, snapshot)
    records = read_records(out)
    expected = {(c["id"], v) for c in snapshot["cases"] for v in VARIANTS}
    if records.keys() - expected:
        raise ValueError("Log zawiera klucze spoza planu eksperymentu")
    scaffolds = {s["id"]: s for s in snapshot["scaffolds"]}
    gold = snapshot["gold"]
    for case in snapshot["cases"]:
        scaffold = scaffolds[case["scaffold"]]
        for variant in VARIANTS:
            key = (case["id"], variant)
            if key in records:
                continue
            result = update(scaffold, case["change"], variant)
            record = {"case": case["id"], "scaffold": scaffold["id"], "variant": variant,
                      "case_kind": case["kind"], **result,
                      "metrics": score(scaffold, case, gold[case["id"]], result)}
            with (out / "revision.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(f"{case['id']} {variant}: {result['status']}")
    from src.revision_analysis import analyze
    analyze(out)


def read_records(out):
    path = Path(out) / "revision.jsonl"
    records = {}
    if path.exists():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                key = (record["case"], record["variant"])
            except (ValueError, KeyError, TypeError) as e:
                raise ValueError(f"Uszkodzony log: wiersz {number}") from e
            if key in records:
                raise ValueError(f"Powtórzony klucz w logu: {key}")
            records[key] = record
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate")
    check.add_argument("data", nargs="?", default="data/orders_revision")
    execute = sub.add_parser("run")
    execute.add_argument("--data", default="data/orders_revision")
    execute.add_argument("--out", required=True)
    report = sub.add_parser("analyze")
    report.add_argument("out")
    args = parser.parse_args()
    try:
        if args.command == "run":
            run(args.data, args.out)
        elif args.command == "analyze":
            from src.revision_analysis import analyze
            analyze(args.out)
        else:
            from src.revision_data import load_dataset, validate
            validate(load_dataset(args.data))
            print("OK: jeden system, 10 scaffoldów, 30 zmian i wzorce")
    except (ValueError, OSError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
