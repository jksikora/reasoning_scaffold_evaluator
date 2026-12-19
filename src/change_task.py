"""Publiczny kontekst próby LLM i prywatne wzorce pilotażu zamówień."""
import json
from pathlib import Path

from src import model, revision, revision_data

CONTEXTS = ("plain", "graph", "graph_revised")
ALL_CONTEXTS = (*CONTEXTS, "graph_guided")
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
    procedures = Path(directory) / "procedures.json"
    if procedures.exists():
        snapshot["procedures"] = json.loads(procedures.read_text(encoding="utf-8"))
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
    elif context in ("graph", "graph_revised"):
        representation = "Graf bazowy (fakty i krawędzie oznaczone ID i statusem):\n"
        representation += "\n".join(compact(a) for a in assumptions)
        representation += "\nWnioski grafu PRZED zgłoszeniem (zbiory ID uzasadnień):\n"
        representation += compact(revision.evaluate(assumptions)["conclusions"])
        if context == "graph_revised":
            change = {"id": "DELTA", "status": "required", "statement": statement}
            result = revision.update(scaffold, change, policy)
            decision = {"APPLIED": "apply", "REPAIRED": "apply", "CONFLICT_PENDING": "pending",
                        "REQUIREMENT_CONFLICT": "escalate"}[result["status"]]
            directive = {"conflict": result["detected_kind"], "decision": decision,
                         "retract": result["removed"]}
            representation += "\nWynik rewizji po DELTA. Użyj tych wartości w odpowiedzi: " + compact(directive)
            representation += "\nWnioski zatwierdzone po rewizji: " + compact(result["approved"]["D"]["conclusions"])
    else:
        raise ValueError(f"Nieznana reprezentacja {context}")
    inferred_decision = {
        "append_detect": "decision=pending.",
        "minimal_repair": "decision=apply. W retract podaj najmniejszy zbiór starych założeń inferred, "
                          "którego wycofanie przywraca spójność. Przy remisie wybierz dowolne minimum.",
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
Brak dowodu oznacza niewiedzę.
Procedury lokalne:
{procedures}

Maszyna bazowa, początek {machine['initial']}, stany końcowe {compact(machine['final'])}.
Słownik maszyny: {compact(system['vocabulary'])}
Przejścia w kolejności [from,event,guard,to]; null oznacza brak warunku:
{edges}

Najpierw oceń spójność po dodaniu DELTA. Dla polityki {policy} wybierz pierwszy pasujący wiersz.
1. Same wymagania required wraz z DELTA są sprzeczne → conflict=required, decision=escalate.
2. Wszystkie założenia wraz z DELTA są sprzeczne, a same wymagania wraz z DELTA są spójne
   → conflict=inferred, {inferred_decision}
3. Wszystkie założenia wraz z DELTA są spójne → conflict=compatible, decision=apply, retract=[].

Przy pending lub escalate zachowaj zatwierdzoną bazę i zwróć retract=[], add=[], remove=[].
Dopiero przy apply zastosuj procedurę, której warunek wynika z założeń po aktualizacji.
Wymagania required i DELTA są chronione.
Zwróć JSON z polami conflict, decision, retract (ID starych hipotez), add i remove
(tylko zmienione przejścia jako obiekty from/event/guard/to).
Zachowaj wszystkie pozostałe przejścia, stany i akcje. Nie przepisuj całej maszyny."""
