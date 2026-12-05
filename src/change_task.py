"""Publiczny kontekst próby LLM i prywatne wzorce pilotażu zamówień."""
import json
from pathlib import Path

from src import model, revision, revision_data

CONTEXTS = ("plain", "graph")
POLICIES = revision.VARIANTS
EDGE_FIELDS = ("from", "event", "guard", "to")
DECISIONS = ("apply", "pending", "escalate")
KINDS = ("compatible", "inferred", "required")


def object_schema(properties):
    return {"type": "object", "properties": properties, "required": list(properties),
            "additionalProperties": False}


def array_schema(items):
    return {"type": "array", "items": items}


STRING = {"type": "string"}
EDGE_SCHEMA = object_schema({"from": STRING, "event": STRING, "guard": {"type": ["string", "null"]}, "to": STRING})
ANSWER_SCHEMA = object_schema({
    "conflict": {"type": "string", "enum": list(KINDS)},
    "decision": {"type": "string", "enum": list(DECISIONS)},
    "retract": array_schema(STRING), "add": array_schema(EDGE_SCHEMA), "remove": array_schema(EDGE_SCHEMA),
})


def edge_tuple(edge):
    return tuple(edge[k] for k in EDGE_FIELDS)


def machine_with_edges(system, edges):
    return {**system["model"], "transitions": [dict(zip(EDGE_FIELDS, edge, strict=True))
            for edge in sorted(edges, key=str)]}


def load_data(directory):
    snapshot = revision_data.load_dataset(directory)
    for name in ("requests", "fsm_gold"):
        snapshot[name] = json.loads((Path(directory) / f"{name}.json").read_text(encoding="utf-8"))
    validate(snapshot)
    return snapshot


def validate(data):
    revision_data.validate(data)
    require = revision_data.require
    system = data["system"]
    base = model.transitions(system["model"])
    require(set(data["requests"]) == {s["id"] for s in data["scaffolds"]}, "Brak opisów scaffoldów")
    require(set(data["fsm_gold"]) == set(data["gold"]), "Niezgodny zestaw wzorców FSM")
    for scaffold in data["scaffolds"]:
        spec = data["requests"][scaffold["id"]]
        tickets, rules = spec["tickets"], spec["rules"]
        require(set(tickets) == set(KINDS) and all(isinstance(t, str) and t.strip() for t in tickets.values()),
                "Każdy scaffold wymaga trzech ticketów")
        require(len(rules) == 2, "Wymagane dwie lokalne procedury FSM")
        original = revision.evaluate(scaffold["assumptions"])
        triggers = []
        for node, value, instruction in rules:
            require(node in scaffold["nodes"] and type(value) is bool and isinstance(instruction, str)
                    and instruction.strip(), "Błędna procedura FSM")
            query = revision.fact_key(node, value)
            require(not revision.holds(query, original), "Procedura jest już aktywna w bazie")
            triggers.append(query)
        exercised = set()
        for case in (c for c in data["cases"] if c["scaffold"] == scaffold["id"]):
            ident = case["id"]
            oracle = data["fsm_gold"][ident]
            require(set(oracle) == {"add", "remove"}, f"Błędne pola wzorca {ident}")
            add, remove = ({tuple(edge) for edge in oracle[key]} for key in ("add", "remove"))
            require(all(len(edge) == 4 for edge in add | remove) and len(add) == len(oracle["add"])
                    and len(remove) == len(oracle["remove"]), f"Błędne przejścia we wzorcu {ident}")
            require(not (add & base) and remove <= base, f"Niewykonalna poprawka {ident}")
            require(bool(add or remove) == (case["kind"] != "required"), f"Pusty lub nadmiarowy wzorzec {ident}")
            target = machine_with_edges(system, (base - remove) | add)
            require(not model.validation_errors(target, system["vocabulary"], system["initial"]),
                    f"Niepoprawna docelowa FSM {ident}")
            if case["kind"] == "required":
                continue
            active_sets = set()
            for removed in data["gold"][ident]["optimal_repairs"]:
                active = [a for a in scaffold["assumptions"] if a["id"] not in removed] + [case["change"]]
                evaluation = revision.evaluate(active)
                active_sets.add(tuple(q for q in triggers if revision.holds(q, evaluation)))
            require(len(active_sets) == 1 and len(next(iter(active_sets))) == 1,
                    f"Równoważne naprawy muszą aktywować tę samą procedurę FSM {ident}")
            exercised.update(next(iter(active_sets)))
        require(len(exercised) == 2, "Każda procedura musi być osiągalna w odrębnym tickecie")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def description(assumption):
    s = assumption["statement"]
    if s["type"] == "fact":
        sentence = f'{s["node"]} ma wartość {compact(s["value"])}'
    else:
        verb = {"requires": "wymaga", "excludes": "wyklucza", "precedes": "poprzedza"}[s["type"]]
        sentence = f'{s["from"]} {verb} {s["to"]}'
        if "when" in s:
            sentence += f', gdy zachodzi {s["when"]}'
    return f'{assumption["id"]} ({assumption["status"]}): {sentence}.'


def make_prompt(system, scaffold, rules, ticket, statement, context, policy):
    """Sygnatura przyjmuje wyłącznie dane wejściowe; bez ID przypadku, wzorca i wyniku rewizji."""
    assumptions = scaffold["assumptions"]
    if context == "plain":
        representation = "Obowiązujące założenia:\n" + "\n".join(description(a) for a in assumptions)
    elif context == "graph":
        representation = "Graf bazowy (fakty i krawędzie oznaczone ID i statusem):\n"
        representation += "\n".join(compact(a) for a in assumptions)
        representation += "\nWnioski grafu PRZED zgłoszeniem (zbiory ID uzasadnień):\n"
        representation += compact(revision.evaluate(assumptions)["conclusions"])
    else:
        raise ValueError(f"Nieznana reprezentacja {context}")
    policy_text = {
        "append_detect": "Dopisz fakt. Przy konflikcie z hipotezą zgłoś pending. Nie wycofuj założeń.",
        "minimal_repair": "Przy konflikcie z hipotezami wycofaj najmniejszą liczbę starych założeń inferred "
                          "przywracającą spójność i zatwierdź zmianę. Przy remisie wybierz dowolne minimum.",
    }[policy]
    nodes = [n for n in system["nodes"] if n["id"] in scaffold["nodes"]]
    machine = system["model"]
    edges = "\n".join(compact(edge_tuple(t)) for t in machine["transitions"])
    procedures = "\n".join(f"Gdy {node} = {compact(value)}: {instruction}" for node, value, instruction in rules)
    return f"""Aktualizujesz proces zamówień na podstawie jednego zgłoszenia. Zwróć propozycję zmiany jako JSON.
Zgłoszenie: {ticket}
Nowe wymagane założenie DELTA (wiążąca interpretacja zgłoszenia): {compact(statement)}

Lokalny słownik: {compact(nodes)}
{representation}

requires przenosi prawdę od źródła do celu. excludes zabrania współprawdziwości.
precedes to ścisła kolejność, jej cykl jest sprzecznością. when aktywuje precedes po wyprowadzeniu warunku.
Brak dowodu oznacza niewiedzę. Wymagań required i DELTA nie wolno wycofywać.
Polityka: {policy_text}
Zmianę zgodną zatwierdź (apply). Gdy same wymagania są sprzeczne, zgłoś escalate.
Przy pending lub escalate zachowaj zatwierdzoną bazę i zwróć trzy puste listy.
Przy apply zastosuj tylko procedurę, której warunek wynika ze zaktualizowanych założeń.
Procedury lokalne:
{procedures}

Maszyna bazowa, początek {machine['initial']}, stany końcowe {compact(machine['final'])}.
Słownik maszyny: {compact(system['vocabulary'])}
Przejścia w kolejności [from,event,guard,to]; null oznacza brak warunku:
{edges}

Podaj conflict (compatible, inferred lub required), decision (apply, pending lub escalate),
retract (ID starych hipotez), add i remove (tylko zmienione przejścia jako obiekty from/event/guard/to).
Zachowaj wszystkie pozostałe przejścia, stany i akcje. Nie przepisuj całej maszyny."""
