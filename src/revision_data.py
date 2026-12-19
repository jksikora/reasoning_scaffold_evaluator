"""Walidacja wspólnego systemu i jawnie zadanych 30 przypadków rewizji."""
import json
from pathlib import Path
import re

from src import model
from src.revision import evaluate, holds, project_relations, RELATIONS

KINDS = {"compatible", "inferred", "required"}
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")


def load_dataset(directory):
    root = Path(directory)
    return {name: json.loads((root / f"{name}.json").read_text(encoding="utf-8"))
            for name in ("system", "scaffolds", "cases", "gold")}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_statement(assumption, nodes):
    require(isinstance(assumption, dict), "Założenie musi być obiektem")
    require(isinstance(assumption.get("id"), str) and IDENTIFIER.fullmatch(assumption["id"]), "Niepoprawne ID założenia")
    require(assumption.get("status") in ("required", "inferred"), "Niepoprawny status założenia")
    statement = assumption.get("statement")
    require(isinstance(statement, dict), "Brak ustrukturyzowanej treści założenia")
    kind = statement.get("type")
    if kind == "fact":
        require(set(statement) == {"type", "node", "value"}, "Fakt wymaga type/node/value")
        require(statement["node"] in nodes and type(statement["value"]) is bool, "Błędny fakt")
    else:
        require(kind in RELATIONS, "Nieznany typ relacji")
        require(set(statement) in ({"type", "from", "to"}, {"type", "from", "to", "when"}), "Błędne pola relacji")
        require(statement["from"] in nodes and statement["to"] in nodes, "Relacja poza słownikiem lokalnym")
        if "when" in statement:
            require(kind == "precedes" and statement["when"] in nodes
                    and nodes[statement["when"]]["kind"] == "condition", "when wymaga relacji precedes i warunku")
        if kind == "precedes":
            require(all(nodes[statement[k]]["kind"] == "milestone" for k in ("from", "to")),
                    "Kolejność musi dotyczyć kamieni milowych, nie równoczesnych stanów")


def validate(snapshot):
    """Sprawdza także zgodność wzorców z Γ; nie wylicza ani nie nadpisuje złotych minimów."""
    try:
        _validate(snapshot)
    except (KeyError, TypeError, IndexError, AttributeError) as e:
        raise ValueError(f"Niepoprawna struktura danych rewizji: {e}") from e


def _validate(snapshot):
    system = snapshot["system"]
    require(system["schema_version"] == 1 and system["system"] == "orders", "Nieobsługiwana wersja lub domena")
    vocab, machine = system["vocabulary"], system["model"]
    require(len(vocab["states"]) == len(set(vocab["states"])) == 18, "System musi mieć 18 różnych stanów")
    require(len(vocab["events"]) == len(set(vocab["events"])) == 15, "System musi mieć 15 różnych akcji")
    for first, second in vocab["exclusive"]:
        require(first != second and first in vocab["guards"] and second in vocab["guards"], "Błędna para warunków")
    errors = model.validation_errors(machine, vocab, system["initial"])
    require(not errors, f"Niepoprawna maszyna: {errors}")
    require(len(machine["transitions"]) == len(model.transitions(machine)) == 60, "Wymagane 60 różnych przejść")
    require(set(machine["states"]) == set(vocab["states"]), "Maszyna pomija stany słownika")
    require(set(machine["states"]) <= model.reachable(machine), "Wszystkie stany muszą być osiągalne")
    nodes = {n["id"]: n for n in system["nodes"]}
    require(len(nodes) == len(system["nodes"]), "Powtórzone węzły")
    pairs = {(t["from"], t["event"]) for t in machine["transitions"]}
    for ident, node in nodes.items():
        require(IDENTIFIER.fullmatch(ident) and node.get("label"), "Węzeł wymaga ID i etykiety")
        require(node["kind"] in ("capability", "condition", "milestone"), "Nieznany typ węzła")
        if node["kind"] == "capability":
            require((node["state"], node["action"]) in pairs, "Możliwość musi odnosić się do pary w systemie bazowym")
        elif node["kind"] == "milestone":
            require(node["state"] in vocab["states"], "Kamień milowy poza systemem")
    scaffolds = {s["id"]: s for s in snapshot["scaffolds"]}
    require(len(scaffolds) == len(snapshot["scaffolds"]) == 10, "Wymagane 10 różnych scaffoldów")
    for scaffold in scaffolds.values():
        require(6 <= len(scaffold["nodes"]) <= 12 and len(set(scaffold["nodes"])) == len(scaffold["nodes"]), "Scaffold: 6–12 różnych węzłów")
        require(set(scaffold["nodes"]) <= nodes.keys(), "Scaffold poza wspólnym słownikiem")
        local = {n: nodes[n] for n in scaffold["nodes"]}
        for ident, point in scaffold.get("layout", {}).items():
            require(ident in local and len(point) == 2 and all(type(v) in (int,float) and 0 <= v <= 1 for v in point),
                    "Niepoprawne współrzędne diagramu")
        assumptions = scaffold["assumptions"]
        require(6 <= len(assumptions) <= 12, "Scaffold: 6–12 założeń")
        require(len({a["id"] for a in assumptions}) == len(assumptions), "Powtórzone ID założeń")
        require(sum(a["status"] == "inferred" for a in assumptions) <= 8, "Za dużo hipotez dla dokładnej enumeracji")
        for a in assumptions:
            validate_statement(a, local)
        require(evaluate(assumptions)["consistent"], f"Niespójna baza {scaffold['id']}")
    cases = snapshot["cases"]
    require(len(cases) == len({c["id"] for c in cases}) == 30, "Wymagane 30 różnych przypadków")
    require(set(snapshot["gold"]) == {c["id"] for c in cases}, "Wzorce nie odpowiadają przypadkom")
    for scaffold_id in scaffolds:
        subset = [c for c in cases if c["scaffold"] == scaffold_id]
        require(len(subset) == 3 and {c["kind"] for c in subset} == KINDS, "Wymagane trzy rodzaje zmian na scaffold")
    for case in cases:
        require(case["scaffold"] in scaffolds and case["kind"] in KINDS, "Nieznany scaffold lub typ zmiany")
        scaffold = scaffolds[case["scaffold"]]
        assumptions = scaffold["assumptions"]
        delta = case["change"]
        validate_statement(delta, {n: nodes[n] for n in scaffold["nodes"]})
        require(delta["status"] == "required" and delta["statement"]["type"] == "fact", "Zmiana musi być wymaganym faktem")
        require(delta["id"] not in {a["id"] for a in assumptions}, "Zmiana musi mieć nowe ID")
        gold = snapshot["gold"][case["id"]]
        require(gold["expected_kind"] == case["kind"], "Niezgodny rodzaj wzorca")
        candidate = evaluate(assumptions + [delta])
        hard = evaluate([a for a in assumptions + [delta] if a["status"] == "required"])
        kind = "compatible" if candidate["consistent"] else "inferred" if hard["consistent"] else "required"
        require(kind == gold["expected_kind"], f"Wzorzec konfliktu niezgodny: {case['id']}")
        actual_cores = {frozenset(c["assumption_ids"]) for c in candidate["conflicts"]}
        require(actual_cores == {frozenset(c) for c in gold["conflict_cores"]}, f"Niezgodne rdzenie: {case['id']}")
        queries = gold["unaffected_queries"]
        require(len(queries) >= 2 and len(queries) == len(set(queries)), "Wymagane co najmniej dwa chronione wnioski")
        base = evaluate(assumptions)
        conflict_ids = set().union(*actual_cores) if actual_cores else set()
        for query in queries:
            require(holds(query, base), "Chroniony wniosek nie wynika z bazy")
            require(any(not conflict_ids.intersection(support) for support in base["conclusions"][query]),
                    "Chroniony wniosek nie ma uzasadnienia niezależnego od konfliktu")
        repairs = gold["optimal_repairs"]
        if kind == "required":
            require(repairs is None and gold["minimum_cost"] is None, "Konflikt wymagań nie ma kosztu naprawy")
        else:
            require(isinstance(repairs, list) and repairs, "Brak jawnych dopuszczalnych napraw")
            require(repairs == sorted(repairs) and len({tuple(r) for r in repairs}) == len(repairs), "Naprawy muszą być różne i posortowane")
            inferred = {a["id"] for a in assumptions if a["status"] == "inferred"}
            for removed in repairs:
                require(removed == sorted(set(removed)) and set(removed) <= inferred, "Naprawa narusza wymaganie lub powtarza ID")
                require(len(removed) == gold["minimum_cost"], "Niespójny koszt wzorca")
                repaired = [a for a in assumptions + [delta] if a["id"] not in removed]
                require(evaluate(repaired)["consistent"], f"Wzorcowa naprawa jest niespójna: {case['id']}")
                require(all(holds(q, evaluate(repaired)) for q in queries), "Naprawa wzorcowa traci niezależny wniosek")
                if kind == "inferred":
                    require(set(removed) & {r["id"] for r in project_relations(assumptions)}, "Naprawa musi sprawdzić wycofanie relacji")
            require((gold["minimum_cost"] == 0) == (kind == "compatible"), "Błędny koszt przypadku zgodnego")
