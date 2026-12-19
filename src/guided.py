"""Rewizja, wybór publicznej procedury i kontrola propozycji bez wzorców oceny."""
import copy
import json

from src import revision, model
from src.change_task import ANSWER_SCHEMA, compact, edge_tuple, machine_with_edges
from src.change_score import parse_answer, expected_decision


def prepare(system, scaffold, statement, policy, procedures):
    change = {"id": "DELTA", "status": "required", "statement": statement}
    result = revision.update(scaffold, change, policy)
    kind = result["detected_kind"]
    directive = {"conflict": kind, "decision": expected_decision(kind, policy), "retract": result["removed"]}
    active = [p for p in procedures if revision.holds(
        revision.fact_key(p["trigger"]["node"], p["trigger"]["value"]), result["approved"]["D"])]
    if directive["decision"] == "apply" and len(active) != 1:
        raise ValueError("Brak jednoznacznej aktywnej procedury biznesowej")
    procedure = active[0] if directive["decision"] == "apply" else None
    return {"revision": result, "directive": directive, "procedure": procedure}


def prompt(system, prepared, ticket):
    procedure = prepared["procedure"]
    edges = []
    if procedure:
        states = {e[0] for e in procedure["add"] + procedure["remove"]}
        edges = [edge_tuple(e) for e in system["model"]["transitions"] if e["from"] in states]
    counts = {k: len(procedure[k]) if procedure else 0 for k in ("add", "remove")}
    return (f"Zadanie: wygeneruj kompletną edycję FSM jako JSON. "
            f"Wymagana liczba obiektów add={counts['add']}, remove={counts['remove']}. "
            "Każdy obiekt przejścia zawiera pola from, event, guard, to.\n"
            f"Zgłoszenie: {ticket}\nWiążący wynik rewizji: {compact(prepared['directive'])}\n"
            f"Zatwierdzone wnioski: {compact(prepared['revision']['approved']['D']['conclusions'])}\n"
            f"Aktywna procedura: {procedure['instruction'] if procedure else 'Brak — wstrzymaj zmianę.'}\n"
            f"Formalne efekty procedury [from,event,guard,to]: {compact({k: procedure[k] for k in ('add', 'remove')} if procedure else {'add': [], 'remove': []})}\n"
            f"Słownik FSM: {compact(system['vocabulary'])}\n"
            f"Lokalne przejścia bazowe [from,event,guard,to]: {compact(edges)}\n"
            "Przepisz decyzję i wycofania z wyniku rewizji. Przy apply wykonaj wyłącznie aktywną procedurę. "
            "Warunek aktywacji procedury nie jest guard przejścia. null oznacza brak guard. "
            "Zachowaj pozostałe przejścia. Przy pending lub escalate zwróć puste add i remove. "
            "Zwróć JSON conflict, decision, retract, add, remove.")


def validate(system, prepared, raw):
    try:
        proposal = parse_answer(raw)
    except (ValueError, TypeError) as error:
        return [str(error)]
    errors = []
    for key, value in prepared["directive"].items():
        actual = proposal[key]
        if (sorted(actual) if key == "retract" else actual) != (sorted(value) if key == "retract" else value):
            errors.append(f"{key}: oczekiwano {compact(value)}")
    procedure = prepared["procedure"] or {"add": [], "remove": []}
    base = model.transitions(system["model"])
    add, remove = ({edge_tuple(e) for e in proposal[k]} for k in ("add", "remove"))
    for key, actual in (("add", add), ("remove", remove)):
        expected = {tuple(e) for e in procedure[key]}
        if len(actual) != len(proposal[key]):
            errors.append(f"{key}: powtórzone przejścia")
        if expected - actual:
            errors.append(f"{key}: brak wymaganych przejść {compact(sorted(expected - actual, key=str))}")
        if actual - expected:
            errors.append(f"{key}: nieuzasadnione przejścia {compact(sorted(actual - expected, key=str))}")
    if add & base or remove - base or add & remove:
        errors.append("Niewykonalna edycja bazowej FSM")
    errors.extend(model.validation_errors(machine_with_edges(system, (base - remove) | add),
                                          system["vocabulary"], system["initial"]))
    return errors


def generate(system, prepared, ticket, backend, seed=17, retry=True):
    initial_prompt = prompt(system, prepared, ticket)
    schema = copy.deepcopy(ANSWER_SCHEMA)
    for key in ("add", "remove"):
        count = len(prepared["procedure"][key]) if prepared["procedure"] else 0
        schema["properties"][key].update(minItems=count, maxItems=count)
    call = backend.chat(initial_prompt, schema, seed=seed)
    attempts = [{"prompt": initial_prompt, "call": call, "errors": validate(system, prepared, call["text"])}]
    if retry and attempts[0]["errors"]:
        correction = (initial_prompt + "\nPoprzednia odpowiedź: " + call["text"] +
                      "\nNaruszenia: " + json.dumps(attempts[0]["errors"], ensure_ascii=False) +
                      "\nPopraw całą odpowiedź.")
        call = backend.chat(correction, schema, seed=seed)
        attempts.append({"prompt": correction, "call": call, "errors": validate(system, prepared, call["text"])})
    return attempts
