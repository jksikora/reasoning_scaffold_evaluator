"""Opisowy raport sparowanych prób LLM, odtwarzany z surowych odpowiedzi i snapshotu."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from src import experiment, guided
from src.change_pilot import read_trials, trial_key, trials
from src.change_score import assess, expected_decision
from src.change_task import KINDS, POLICIES, validate
from src.revision_analysis import table


def ratio(a, b):
    return f"{a}/{b}" if b else "—"


def count(rows, key):
    return sum(r.get(key, 0) or 0 for r in rows)


def subset(rows, **filters):
    return [r for r in rows if all(r[key] == value for key, value in filters.items())]


def draw(rows, out, contexts):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True, constrained_layout=True)
    for ax, policy, title in zip(axes, POLICIES, ("Dopisanie i wykrycie", "Minimalna rewizja")):
        handles = []
        width = .84 / len(contexts)
        for index, (context, color) in enumerate(zip(contexts, ("#54718a", "#a14c26", "#32765c", "#7056a1"))):
            offset = (index - (len(contexts) - 1) / 2) * width
            for i, kind in enumerate(KINDS):
                group = subset(rows, context=context, policy=policy, kind=kind)
                n, k = len(group), count(group, "success")
                x = i + offset
                if n:
                    ax.bar(x, k / n, width * .92, color=color)
                ax.text(x, (k / n if n else 0) + .025, ratio(k, n), ha="center", fontsize=9, color=color)
            handles.append(Patch(color=color, label={"plain": "Opis", "graph": "Graf", "graph_revised": "Po rewizji", "graph_guided": "Z kontrolą"}[context]))
        ax.set_xticks(range(3), ("Zgodna", "Konflikt\nz hipotezą", "Konflikt\nwymagań"))
        ax.set_xlim(-.5, 2.5)
        ax.set_ylim(0, 1.16)
        ax.set_title(title)
        ax.legend(handles=handles, loc="upper center", ncol=2, bbox_to_anchor=(.5, -.16))
    axes[0].set_ylabel("Udział w pełni poprawnych odpowiedzi")
    fig.savefig(out / "outcomes.png", dpi=150)
    plt.close(fig)


def analyze(out):
    out = Path(out)
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    if config.get("experiment_type") != "orders_llm_revision":
        raise ValueError("Oczekiwano manifestu pilotażu LLM zamówień")
    data = experiment.frozen_data(out, config)
    validate(data)
    cases = {c["id"]: c for c in data["cases"]}
    scaffolds = {s["id"]: s for s in data["scaffolds"]}
    rows = []
    examples = {}
    for r in read_trials(out, config, data).values():
        case = cases[r["case"]]
        extra_errors = ()
        attempts = r.get("attempts") or [{"call": r["call"]}]
        if r["context"] == "graph_guided":
            prepared = guided.prepare(data["system"], scaffolds[case["scaffold"]], case["change"]["statement"],
                                      r["policy"], data["procedures"][case["scaffold"]])
            extra_errors = guided.validate(data["system"], prepared, r["call"]["text"])
            first_errors = guided.validate(data["system"], prepared, attempts[0]["call"]["text"])
        else:
            first_errors = ()
        first = assess(data["system"], scaffolds[case["scaffold"]], case, r["policy"],
                       data["gold"][case["id"]], data["fsm_gold"][case["id"]], attempts[0]["call"]["text"], first_errors)
        result = assess(data["system"], scaffolds[case["scaffold"]], case, r["policy"],
                        data["gold"][case["id"]], data["fsm_gold"][case["id"]], r["call"]["text"], extra_errors)
        proposal = result["proposal"] or {}
        rows.append({"case": case["id"], "scaffold": case["scaffold"], "kind": case["kind"],
                     "context": r["context"], "policy": r["policy"], "rep": r["rep"],
                     "conflict": proposal.get("conflict"), "decision": proposal.get("decision"),
                     "errors": " | ".join(result["errors"]), **result["metrics"],
                     "first_success": first["metrics"]["success"], "attempt_count": len(attempts),
                     **{k: sum(a["call"].get(k) or 0 for a in attempts) for k in ("prompt_tokens", "output_tokens", "seconds")},
                     "done_reason": r["call"].get("done_reason")})
        m = result["metrics"]
        if not m["success"]:
            key = trial_key(case, r["context"], r["policy"], r["rep"])
            symptoms = list(result["errors"])
            if not m["classification_correct"]:
                symptoms.append(f"klasa {proposal.get('conflict', '—')} (wzorzec {case['kind']})")
            for label, metric in (("brakujące dodania", "missing_additions"), ("brakujące usunięcia", "missing_removals"),
                                  ("nadmiarowe dodania", "hallucinated_transitions"), ("regresje", "regressions")):
                if m.get(metric):
                    symptoms.append(f"{label} ({m[metric]})")
            if m.get("repair_cost") is not None and m["repair_cost"] != m["minimum_cost"]:
                symptoms.append(f"wycofania {m['repair_cost']} (wzorzec {m['minimum_cost']})")
            examples.setdefault((r["policy"], r["context"]), [r["policy"], r["context"], case["id"],
                                ". ".join(symptoms) or "decyzja lub wycofania niezgodne z wzorcem",
                                f"[Odpowiedź](trials/{key}.json)"])
    columns = list(dict.fromkeys(k for row in rows for k in row)) or ["case", "context", "policy", "rep", "success"]
    with (out / "cases.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    total = sum(1 for _ in trials(config, data))
    coverage = "kompletny dla wybranego zakresu" if len(rows) == total else "niepełny"
    lines = ["# Pilotaż aktualizacji procesu zamówień przez LLM", "",
             f"Model `{config['llm']['model']}`, scaffoldy {', '.join(config['scaffolds'])}, "
             f"powtórzenia {config['reps']}. Zapisano {len(rows)}/{total} odpowiedzi. Przebieg {coverage}.",
             "", "Pełny sukces wymaga poprawnej klasyfikacji, decyzji, zgodnej z polityką rewizji "
             "i dokładnej zmiany przejść. Przy eskalacji lub oczekiwaniu poprawna jest pusta poprawka. "
             "Błąd formatu liczy się jako niepowodzenie.", "", "![Wyniki według rodzaju zmiany](outcomes.png)",
             "", "## Wynik według polityki i kontekstu", ""]
    overall, detail, paired = [], [], []
    for policy in POLICIES:
        for context in config["contexts"]:
            group = subset(rows, context=context, policy=policy)
            n = len(group)
            overall.append([policy, context, n] + [ratio(count(group, k), n) for k in
                           ("parsed", "detection_correct", "classification_correct", "decision_correct", "graph_correct", "fsm_correct", "success")])
            for apply in (True, False):
                chunk = [r for r in group if (expected_decision(r["kind"], policy) == "apply") == apply]
                overall[-1].append(ratio(count(chunk, "fsm_correct"), len(chunk)))
            for kind in KINDS:
                chunk = subset(group, kind=kind)
                parsed = [r for r in chunk if r["parsed"]]
                detail.append([policy, context, kind, ratio(count(chunk, "success"), len(chunk)),
                               ratio(count(parsed, "candidate_consistent"), len(parsed)),
                               ratio(count(parsed, "approved_consistent"), len(parsed)),
                               ratio(count(parsed, "change_committed"), len(parsed)),
                               ratio(count(parsed, "unaffected_preserved"), count(parsed, "unaffected_total")),
                               *[count(parsed, k) if parsed else "—" for k in ("changed_assumptions", "changed_relations",
                                 "changed_conclusions", "hallucinated_transitions", "regressions")]])
        for left, right in zip(config["contexts"], config["contexts"][1:]):
            for metric in ("fsm_correct", "success"):
                a, b = [{(r["case"], r["rep"]): r[metric] for r in subset(rows, context=c, policy=policy)}
                        for c in (left, right)]
                keys = a.keys() & b.keys()
                pairs = [(a[k], b[k]) for k in keys]
                paired.append([policy, left, right, metric, len(keys),
                               *[pairs.count(pair) for pair in ((True, False), (False, True),
                                                                (True, True), (False, False))]])
    lines.extend([table(["Polityka", "Kontekst", "N", "Format", "Detekcja", "Klasa", "Decyzja", "Rewizja", "FSM", "Pełny sukces", "FSM przy wdrożeniu", "FSM przy wstrzymaniu"], overall),
                  "", "## Porównanie w parach", "",
                  "Para obejmuje ten sam przypadek, model, ziarno i politykę. Tabela uwzględnia kompletne pary.", "",
                  table(["Polityka", "A", "B", "Miara", "Pary", "Tylko A", "Tylko B", "Oba poprawne", "Oba błędne"], paired),
                  "", "## Skutki propozycji", "",
                  "Spójność i zachowanie wniosków obliczono dla odczytanych propozycji. Kandydat zawiera nowy fakt. "
                  "Zatwierdzony stan przy wstrzymaniu lub błędzie wykonania zachowuje bazę. "
                  "Kolumny Δ podają sumę liczby zmienionych elementów kandydata względem bazy. "
                  "Nadmiarowe przejścia i utracone stare przejścia są liczone względem wzorca danej polityki.", "",
                  table(["Polityka", "Kontekst", "Rodzaj", "Sukces", "Spójny kand.", "Spójny zatw.", "Wdrożono",
                         "Zachowane wnioski", "ΔA", "ΔR", "ΔD", "Nadmiarowe przejścia", "Regresje"], detail), "",
                  "Każdy wiersz cases.csv odpowiada jednej odpowiedzi. Zawiera również liczbę wycofań, koszt, "
                  "minimum wzorcowe, brakujące operacje, nowe symbole, czas i tokeny. W trials/ zapisano pełne "
                  "prompty, odpowiedzi i odtworzone modele. Wyniki opisują wybrane scenariusze jednego systemu."])
    if "graph_revised" in config["contexts"]:
        lines.extend(["", "W graph_revised algorytm dostarcza diagnozę i wycofania. Kolumna FSM mierzy poprawność edycji wykonanej przez model."])
    if "graph_guided" in config["contexts"]:
        lines.extend(["", "## Wpływ korekty", "",
                      table(["Polityka", "Pierwsza próba", "Ostatnia próba", "Korekty", "Tokeny wej.", "Tokeny wyj.", "Sekundy"],
                            [[p, ratio(count(g, "first_success"), len(g)), ratio(count(g, "success"), len(g)),
                              count(g, "attempt_count") - len(g), count(g, "prompt_tokens"), count(g, "output_tokens"),
                              round(count(g, "seconds"), 2)] for p in POLICIES
                             for g in [subset(rows, context="graph_guided", policy=p)]])])
    current_hashes = experiment.source_hashes()
    if examples:
        lines.extend(["", "## Przykładowe rozbieżności", "",
                      "Pierwsza rozbieżność według ID przypadku dla każdej kombinacji polityki i kontekstu.", "",
                      table(["Polityka", "Kontekst", "Przypadek", "Zaobserwowane różnice", "Zapis próby"],
                            examples.values())])
    changed = sorted(k for k in current_hashes.keys() | config["source_hashes"].keys()
                     if current_hashes.get(k) != config["source_hashes"].get(k))
    if changed:
        lines.extend(["", "Raport przeliczono po zmianie następujących plików od czasu rozpoczęcia generacji: "
                      + ", ".join(f"`{path}`" for path in changed) + "."])
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    draw(rows, out, config["contexts"])
