"""Rekonstrukcja i ocena propozycji LLM. Brak automatycznej naprawy odpowiedzi."""
import json

from src import model, revision
from src.change_task import ANSWER_SCHEMA, DECISIONS, KINDS, edge_tuple, machine_with_edges


def parse_answer(text):
    proposal = json.loads(text)
    if not isinstance(proposal, dict) or set(proposal) != set(ANSWER_SCHEMA["required"]):
        raise ValueError("Oczekiwano conflict, decision, retract, add i remove")
    if proposal["conflict"] not in KINDS or proposal["decision"] not in DECISIONS:
        raise ValueError("Nieznany rodzaj konfliktu lub decyzja")
    for key in ("retract", "add", "remove"):
        if not isinstance(proposal[key], list):
            raise ValueError(f"{key} wymaga listy")
    if not all(isinstance(ident, str) for ident in proposal["retract"]):
        raise ValueError("retract wymaga ID")
    for edge in proposal["add"] + proposal["remove"]:
        if not isinstance(edge, dict) or set(edge) != {"from", "event", "guard", "to"}:
            raise ValueError("Przejście wymaga from, event, guard, to")
        if not all(isinstance(edge[k], str) for k in ("from", "event", "to")) or not (
                edge["guard"] is None or isinstance(edge["guard"], str)):
            raise ValueError("Błędny typ wartości przejścia")
    return proposal


def expected_decision(kind, policy):
    if kind == "required":
        return "escalate"
    if kind == "inferred" and policy == "append_detect":
        return "pending"
    return "apply"


def assess(system, scaffold, case, policy, gold, fsm_gold, raw, extra_errors=()):
    try:
        proposal = parse_answer(raw)
    except (ValueError, TypeError) as error:
        return {"proposal": None, "errors": [str(error)], "metrics": {
            "parsed": False, "detection_correct": False, "classification_correct": False,
            "decision_correct": False, "graph_correct": False, "fsm_correct": False, "success": False}}

    base = scaffold["assumptions"]
    ids = {a["id"]: a["status"] for a in base}
    removed = set(proposal["retract"])
    add = {edge_tuple(t) for t in proposal["add"]}
    drop = {edge_tuple(t) for t in proposal["remove"]}
    errors = list(extra_errors)
    if len(removed) != len(proposal["retract"]) or any(ids.get(i) != "inferred" for i in removed):
        errors.append("Wycofanie nieznanego, wymaganego lub powtórzonego ID")
    if removed and policy == "append_detect":
        errors.append("Polityka dopisania zabrania wycofań")
    apply = proposal["decision"] == "apply"
    if not apply and (removed or add or drop):
        errors.append("Zmiany przy decyzji o wstrzymaniu")
    base_edges = model.transitions(system["model"])
    if len(add) != len(proposal["add"]) or len(drop) != len(proposal["remove"]):
        errors.append("Powtórzone operacje na przejściach")
    if add & base_edges or drop - base_edges or add & drop:
        errors.append("Próba dodania istniejącego lub usunięcia nieistniejącego przejścia")

    candidate_edges = (base_edges - drop) | add
    candidate_machine = machine_with_edges(system, candidate_edges)
    fsm_errors = model.validation_errors(candidate_machine, system["vocabulary"], system["initial"])
    errors.extend(fsm_errors)
    after = revision.scaffold_state([a for a in base if a["id"] not in removed] + [case["change"]])
    original = revision.scaffold_state(base)
    if apply and not after["D"]["consistent"]:
        errors.append("Próba zatwierdzenia sprzecznego kandydata")
    approved = apply and not errors
    approved_graph = after if approved else original

    kind = gold["expected_kind"]
    decision = expected_decision(kind, policy)
    target_add = {tuple(t) for t in fsm_gold["add"]} if decision == "apply" else set()
    target_drop = {tuple(t) for t in fsm_gold["remove"]} if decision == "apply" else set()
    correct_repair = (sorted(removed) in gold["optimal_repairs"] if decision == "apply" else not removed)
    detected = proposal["conflict"]
    queries = gold["unaffected_queries"]
    def preserved(graph):
        return sum(revision.holds(q, graph["D"]) for q in queries)
    edited_relations = {r["id"] for r in original["R"]} ^ {r["id"] for r in after["R"]}
    hallucinated = add - target_add
    regressions = (drop & base_edges) - target_drop
    correct_decision = proposal["decision"] == decision
    graph_correct = (detected == kind and correct_decision and correct_repair
                     and len(proposal["retract"]) == len(removed)
                     and (not apply or after["D"]["consistent"]) and preserved(after) == len(queries))
    fsm_correct = (add == target_add and drop == target_drop and not fsm_errors
                   and len(proposal["add"]) == len(add) and len(proposal["remove"]) == len(drop))
    metrics = {
        "parsed": True, "detection_correct": (detected != "compatible") == (kind != "compatible"),
        "classification_correct": detected == kind, "decision_correct": correct_decision,
        "graph_correct": graph_correct, "fsm_correct": fsm_correct,
        "success": graph_correct and fsm_correct and not errors,
        "candidate_consistent": after["D"]["consistent"], "approved_consistent": approved_graph["D"]["consistent"],
        "change_committed": approved, "requirements_preserved": not any(ids.get(i) == "required" for i in removed),
        "unaffected_preserved": preserved(after), "unaffected_total": len(queries),
        "approved_unaffected_preserved": preserved(approved_graph),
        "changed_assumptions": 1 + len(removed & ids.keys()), "retracted_existing": len(removed & ids.keys()),
        "unknown_assumption_ids": len(removed - ids.keys()), "changed_relations": len(edited_relations),
        "changed_conclusions": len(original["D"]["conclusions"].keys() ^ after["D"]["conclusions"].keys()),
        "repair_cost": len(removed) if approved else None,
        "minimum_cost": gold["minimum_cost"] if decision == "apply" else None,
        "changed_transitions": len(base_edges ^ candidate_edges),
        "hallucinated_transitions": len(hallucinated), "regressions": len(regressions),
        "missing_additions": len(target_add - add), "missing_removals": len(target_drop - drop),
        "unknown_symbols": len({val for t in add | drop for val, vocab_key in
            zip(t, ("states", "events", "guards", "states")) if val is not None
            and val not in system["vocabulary"][vocab_key]}),
    }
    return {"proposal": proposal, "errors": errors, "metrics": metrics,
            "candidate_graph": after, "approved_graph": approved_graph,
            "candidate_machine": candidate_machine,
            "approved_machine": candidate_machine if approved else system["model"]}
