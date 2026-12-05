"""Raport i diagramy rewizji, odtwarzalne wyłącznie ze snapshotu przebiegu."""
import csv
import json
import math
from pathlib import Path
import statistics
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from src.revision import (VARIANTS, evaluate, fact_key, load_snapshot, read_records,
                          scaffold_state, score)
from src.revision_data import validate

LABELS = {"append_detect": "Dopisanie i wykrycie", "minimal_repair": "Minimalna rewizja",
          "compatible": "Zmiana zgodna", "inferred": "Konflikt z hipotezą", "required": "Konflikt wymagań",
          "APPLIED": "PRZYJĘTA", "REPAIRED": "NAPRAWIONA", "CONFLICT_PENDING": "KONFLIKT — OCZEKUJE",
          "REQUIREMENT_CONFLICT": "KONFLIKT WYMAGAŃ"}
COLORS = {"append_detect": "#5279a8", "minimal_repair": "#db7839"}


def table(header, rows):
    def cell(value):
        if value is None:
            return "–"
        if isinstance(value, float):
            return f"{value:.3f}"
        return str(value).replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                     + ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows])


def average(records, metric):
    values = [r["metrics"][metric] for r in records if r["metrics"][metric] is not None]
    return statistics.mean(values) if values else None


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_system(system, out):
    states, actions = system["vocabulary"]["states"], system["vocabulary"]["events"]
    counts = [[sum(t["from"] == s and t["event"] == a for t in system["model"]["transitions"])
               for a in actions] for s in states]
    fig, ax = plt.subplots(figsize=(11, 9))
    ax.imshow(counts, cmap="Blues", vmin=0, vmax=max(map(max, counts)), aspect="auto")
    for i, row in enumerate(counts):
        for j, count in enumerate(row):
            if count:
                ax.text(j, i, str(count), ha="center", va="center", color="white" if count >= 2 else "#163753", fontsize=9)
    ax.set_xticks(range(len(actions)), actions, rotation=45, ha="right")
    ax.set_yticks(range(len(states)), states)
    ax.set_title("Wspólny system: 18 stanów, 15 akcji, 60 przejść", loc="left", pad=15)
    ax.set_xlabel("akcja; liczba przejść dla pary (stan, akcja), z uwzględnieniem warunków")
    save(fig, out / "plot_system.png")


def plot_outcomes(records, out):
    metrics = ["detection_correct", "candidate_consistent_after", "approved_consistent", "change_accepted", "unaffected_preservation"]
    labels = ["detekcja", "spójny\nkandydat", "spójny\nzatwierdzony", "zmiana\nprzyjęta", "niezwiązane\nwnioski"]
    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
    for ax, kind in zip(axes, ("compatible", "inferred", "required")):
        for variant, offset in zip(VARIANTS, (-0.19, 0.19)):
            subset = [r for r in records if r["variant"] == variant and r["case_kind"] == kind]
            vals = [average(subset, metric) for metric in metrics]
            xs = [i + offset for i in range(len(metrics))]
            ax.bar(xs, [v if v is not None else 0 for v in vals], width=.36,
                   color=COLORS[variant], label=f"{LABELS[variant]} (n={len(subset)})")
            for x, val in zip(xs, vals):
                ax.text(x, (val or 0) + .025, "–" if val is None else f"{val:.0%}", ha="center", fontsize=8)
        ax.set_title(LABELS[kind], loc="left")
        ax.set_xticks(range(len(labels)), labels, fontsize=8)
        ax.set_ylim(0, 1.24)
        ax.set_yticks([0, .25, .5, .75, 1])
        ax.grid(axis="y", alpha=.15)
        ax.legend(frameon=False, fontsize=7, loc="upper center")
    axes[0].set_ylabel("udział poprawnych wyników / zachowanych wniosków")
    fig.suptitle("Detekcja, spójność i przyjęcie nowej informacji — dwa algorytmy, 30 przypadków")
    save(fig, out / "plot_outcomes.png")


def plot_cost(records, snapshot, out):
    cases = [c for c in snapshot["cases"] if c["kind"] == "inferred"]
    lookup = {(r["case"], r["variant"]): r for r in records}
    minima = [snapshot["gold"][c["id"]]["minimum_cost"] for c in cases]
    actual = [lookup.get((c["id"], "minimal_repair"), {}).get("repair_cost") for c in cases]
    fig, ax = plt.subplots(figsize=(11, 4.5))
    xs = list(range(len(cases)))
    ax.bar([x-.19 for x in xs], minima, width=.36, color="#a6afb8", label="Minimum ustalone we wzorcu")
    ax.bar([x+.19 for x in xs], [v or 0 for v in actual], width=.36, color=COLORS["minimal_repair"], label="Wycofania algorytmu")
    for x, val in zip(xs, actual):
        ax.text(x+.19, (val or 0)+.07, "–" if val is None else str(val), ha="center", fontsize=9)
    ax.set_xticks(xs, [c["scaffold"] for c in cases])
    ax.set_yticks(range(max(minima)+1))
    ax.set_ylim(0, max(minima)+.9)
    ax.set_ylabel("liczba wycofanych starych hipotez")
    ax.set_title("Minimalność napraw — przypadki konfliktu z hipotezą", loc="left")
    ax.legend(frameon=False, loc="upper center", fontsize=9)
    ax.set_xlabel("Wariant kontrolny nie naprawia konfliktów: koszt naprawy jest nieokreślony, nie równy zero.", fontsize=9)
    save(fig, out / "plot_repair_cost.png")


def positions(scaffold, compatible_case):
    audit = ["audit_event_received", "audit_recorded", "audit_trace_available"]
    fresh = compatible_case["change"]["statement"]["node"]
    effect = next(a["statement"]["to"] for a in scaffold["assumptions"]
                  if a["statement"]["type"] == "requires" and a["statement"]["from"] == fresh)
    main = [n for n in scaffold["nodes"] if n not in audit and n not in (fresh, effect)]
    result = {n: (.12 + i*.38, .22) for i, n in enumerate(audit)}
    result[fresh], result[effect] = (.25, .045), (.75, .045)
    for i, n in enumerate(main):
        angle = math.pi/2 + i*2*math.pi/len(main)
        result[n] = (.5 + .35*math.cos(angle), .66 + .23*math.sin(angle))
    result.update(scaffold.get("layout", {}))
    return result


def draw_state(ax, state, nodes, layout, title, removed_edges=None):
    ax.set_xlim(-.03, 1.03)
    ax.set_ylim(-.05, 1.05)
    ax.axis("off")
    ax.set_title(title, fontsize=10, pad=5)
    proofs = state["D"]["conclusions"]
    conflicting_ids = {i for conflict in state["D"]["conflicts"] for i in conflict["assumption_ids"]}
    patches = {}
    for ident, (x, y) in layout.items():
        positive, negative = fact_key(ident) in proofs, fact_key(ident,False) in proofs
        fill = "#fbd7d9" if positive and negative else "#e2f1e7" if positive else "#fff0e1" if negative else "#f5f6f7"
        label = "\n".join(textwrap.wrap(nodes[ident]["label"], 19))
        if positive or negative:
            label += "\n" + ("+ / −" if positive and negative else "+" if positive else "−")
            seeds = [a for a in state["A"] if a["statement"]["type"] == "fact" and a["statement"]["node"] == ident]
            label += "\n" + ("; ".join(("Δ" if a["id"].startswith("NEW_") else a["id"])
                                       + (" W" if a["status"] == "required" else " H") for a in seeds) or "Γ")
        height = max(.09, .021*(label.count("\n")+1)+.026)
        patch = FancyBboxPatch((x-.105,y-height/2),.21,height, boxstyle="round,pad=0.005",
                               facecolor=fill, edgecolor="#b12d32" if positive and negative else "#75818c", zorder=3)
        patches[ident] = patch
        ax.add_patch(patch)
        ax.text(x,y,label,ha="center",va="center",fontsize=6.8,zorder=4)
    drawn = state["R"] + (removed_edges or [])
    for edge in drawn:
        start, end = layout[edge["from"]], layout[edge["to"]]
        removed = edge in (removed_edges or [])
        active = not edge.get("when") or fact_key(edge["when"]) in proofs
        assumption = next((a for a in state["A"] if a["id"] == edge["id"]), None)
        inferred = assumption is None or assumption["status"] == "inferred"
        color = "#b12d32" if removed or edge["id"] in conflicting_ids else {
            "requires":"#2c7963", "excludes":"#b76c20", "precedes":"#396cab"}[edge["type"]]
        style = ":" if not active else "--" if inferred else "-"
        reciprocal = any(e["from"] == edge["to"] and e["to"] == edge["from"] for e in drawn)
        radius = .22 if reciprocal else .05
        arrow = FancyArrowPatch(start, end, arrowstyle="<->" if edge["type"] == "excludes" else "-|>",
                                connectionstyle=f"arc3,rad={radius}", mutation_scale=11,
                                patchA=patches[edge["from"]], patchB=patches[edge["to"]],
                                shrinkA=3, shrinkB=3, color=color, linestyle=style,
                                linewidth=1.5, alpha=.45 if removed or not active else .9, zorder=1)
        ax.add_patch(arrow)
        dx, dy = end[0]-start[0], end[1]-start[1]
        length = math.hypot(dx,dy) or 1
        offset = .105 if reciprocal else .035
        x = (start[0]+end[0])/2 + offset*dy/length
        y = (start[1]+end[1])/2 - offset*dx/length
        label = ("× " if removed else "") + edge["id"] + ": " + edge["type"]
        if edge.get("when"):
            label += "\ngdy: " + textwrap.shorten(nodes[edge["when"]]["label"], width=25, placeholder="…")
        ax.text(x, y, label, fontsize=6.5, ha="center", va="center",
                color=color, bbox=dict(facecolor="white", edgecolor="none", alpha=.85, pad=.5), zorder=2)



def plot_scaffolds(snapshot, lookup, out):
    folder = out / "diagrams"
    folder.mkdir(exist_ok=True)
    nodes = {n["id"]:n for n in snapshot["system"]["nodes"]}
    for scaffold in snapshot["scaffolds"]:
        cases = [c for c in snapshot["cases"] if c["scaffold"] == scaffold["id"]]
        layout = positions(scaffold, next(c for c in cases if c["kind"] == "compatible"))
        fig, axes = plt.subplots(3,3,figsize=(19,16))
        base = scaffold_state(scaffold["assumptions"])
        for row, case in enumerate(cases):
            result = lookup.get((case["id"], "minimal_repair"))
            if not result:
                for ax in axes[row]:
                    ax.axis("off")
                    ax.text(.5,.5,f"{case['id']}: brak wyniku",ha="center")
                continue
            draw_state(axes[row][0], base, nodes, layout, LABELS[case["kind"]]+"\nBaza — spójna")
            delta = case["change"]["statement"]
            short_delta = "\n".join(textwrap.wrap(nodes[delta["node"]]["label"], 42))
            draw_state(axes[row][1], result["candidate_before"], nodes, layout,
                       "Kandydat / wariant kontrolny\nΔ: "+short_delta+f" = {delta['value']}")
            after = result["approved"]
            absent = [r for r in base["R"] if r["id"] in result["removed"]]
            caption = ("Konflikt wymagań — pozostaje baza" if not result["change_accepted"] else
                       "Zatwierdzony; wycofano: "+(", ".join(result["removed"]) or "nic"))
            draw_state(axes[row][2], after, nodes, layout, caption, absent)
        fig.suptitle(f"{scaffold['id']} — {scaffold['title']}",fontsize=17)
        fig.text(.5,.01,"Linia ciągła: wymaganie; przerywana: hipoteza; kropkowana: nieaktywna kolejność. "
                 "Czerwony: konflikt / wycofanie. Zielony węzeł: +; pomarańczowy: −; różowy: oba.\n"
                 "W: wymaganie; H: odwoływalna hipoteza; Γ: fakt wyprowadzony. "
                 "Każdy wiersz startuje z tej samej bazy. Wariant kontrolny przy konflikcie zachowuje zatwierdzoną bazę.",
                 ha="center",fontsize=9)
        fig.tight_layout(rect=(0,.045,1,.97))
        fig.savefig(folder/f"{scaffold['id']}.png",dpi=150)
        plt.close(fig)


def analyze(out):
    out = Path(out)
    config, snapshot = load_snapshot(out)
    validate(snapshot)
    records = read_records(out)
    cases = {c["id"]:c for c in snapshot["cases"]}
    scaffolds = {s["id"]:s for s in snapshot["scaffolds"]}
    expected = {(c,v) for c in cases for v in VARIANTS}
    if records.keys() - expected:
        raise ValueError("Nieznane przypadki lub warianty w logu")
    # Wyniki odtwarzamy z zatwierdzonych założeń, nie ze starych metryk i cache'u D.
    for key, record in records.items():
        case = cases[key[0]]
        if record["scaffold"] != case["scaffold"] or record["case_kind"] != case["kind"]:
            raise ValueError("Log nie odpowiada przypadkowi ze snapshotu")
        for name in ("candidate_before", "candidate_after", "approved"):
            record[name] = scaffold_state(record[name]["A"])
        record["metrics"] = score(scaffolds[case["scaffold"]], case, snapshot["gold"][case["id"]], record)
    values = list(records.values())
    csv_rows = [{"case":r["case"], "scaffold":r["scaffold"], "kind":r["case_kind"], "variant":r["variant"],
                 "status":r["status"], "removed":" ".join(r["removed"]),
                 "optimal_repairs":json.dumps(r["optimal_repairs"]), **r["metrics"]} for r in values]
    if csv_rows:
        with (out/"cases.csv").open("w",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(csv_rows[0]))
            writer.writeheader()
            writer.writerows(csv_rows)
    complete = records.keys() == expected
    summary=[]
    for kind in ("compatible","inferred","required"):
        for variant in VARIANTS:
            selected=[r for r in values if r["case_kind"]==kind and r["variant"]==variant]
            summary.append([LABELS[kind],LABELS[variant],len(selected)] +
                           [average(selected,k) for k in ("detection_correct","classification_correct","localization_correct",
                            "candidate_consistent_after","approved_consistent","change_accepted","unaffected_preservation")])
    state_pairs={(t["from"],t["event"]) for t in snapshot["system"]["model"]["transitions"]}
    report=[f"# Rewizja scaffoldów — {out.name}","",
            "**Rzeczywiste wykonanie dwóch deterministycznych algorytmów. Bez LLM, bez odpowiedzi symulowanych.**","",
            f"Status: **{'KOMPLETNY' if complete else 'NIEPEŁNY'}**; wyniki: {len(records)}/60; brakujące: {len(expected-records.keys())}.","",
            f"Jeden system zamówień: 18 stanów, 15 akcji, 60 przejść; {len(state_pairs)} wykorzystanych par (stan, akcja) z 270 możliwych. "
            "Dziesięć lokalnych scaffoldów, po trzy niezależne zmiany. To 30 przykładów jednego systemu, nie 10 niezależnych systemów.","",
            "Każdy przypadek zaczyna się od własnej niezmienionej bazy. Zmiany są gotowymi wymaganymi faktami. "
            "Nie oceniamy odczytu języka naturalnego ani generowania maszyny stanów.","",
            "## Wyniki według rodzaju zmiany","",
            "Udziały liczone na dostępnych rekordach; n jest podane osobno. Spójność kandydata i zatwierdzonego grafu "
            "są rozdzielone, żeby rollback nie ukrywał nieprzyjęcia zmiany.","",
            table(["zmiana","algorytm","n","detekcja","klasyfikacja","rdzenie","kandydat spójny","zatwierdzony spójny","zmiana przyjęta","niezwiązane wnioski"],summary),"",
            "![Wyniki algorytmów](plot_outcomes.png)","",
            "## Minimalność i ochrona wymagań","",
            "Minimum to liczba wycofanych starych założeń inferred. Dopisanie nowego faktu nie jest kosztem naprawy. "
            "Wymagania i nowy fakt są chronione. Sprawdzamy wszystkie podzbiory według rosnącej liczebności i zapisujemy wszystkie optima; "
            "wybieramy pierwsze według ID. Nowy fakt sprzeczny z wymaganiami pozostaje pending, a zatwierdzona baza nie jest modyfikowana.","",
            "Wariant kontrolny nie naprawia: przy konflikcie koszt naprawy i luka do minimum mają wartość pustą, nie zero. "
            "Wycofania A, zmiany relacji R i zmiany wniosków D to różne wielkości; szczegóły są w cases.csv.","",
            table(["algorytm","wymagania zachowane","wynik zgodny ze wzorcem","pełny zbiór optimów zgodny"],
                  [[LABELS[v], average([r for r in values if r['variant']==v], 'requirements_preserved'),
                    average([r for r in values if r['variant']==v], 'gold_outcome_correct'),
                    average([r for r in values if r['variant']==v], 'all_optima_correct') if v == 'minimal_repair' else 'nie szuka napraw']
                   for v in VARIANTS]),"",
            "![Minimalność napraw](plot_repair_cost.png)","", "## Wszystkie przypadki","",
            table(["przypadek","kontrolny","rewizja","minimum","wycofano","optima","luka","zachowane wnioski"],
                  [[c["id"],LABELS.get(records.get((c["id"],"append_detect"),{}).get("status"),"brak"),
                    LABELS.get(records.get((c["id"],"minimal_repair"),{}).get("status"),"brak"),
                    snapshot["gold"][c["id"]]["minimum_cost"],
                    ", ".join(records.get((c["id"],"minimal_repair"),{}).get("removed",[])) or "–",
                    len(records[(c["id"],"minimal_repair")]["optimal_repairs"]) if (c["id"],"minimal_repair") in records
                    and records[(c["id"],"minimal_repair")]["optimal_repairs"] is not None else None,
                    records.get((c["id"],"minimal_repair"),{}).get("metrics",{}).get("optimality_gap"),
                    records.get((c["id"],"minimal_repair"),{}).get("metrics",{}).get("unaffected_preservation")]
                   for c in snapshot["cases"]]),"",
            "## Wspólny system","", "![Połączenia stanów i akcji](plot_system.png)","",
            "## Diagramy przed, po dopisaniu i po rewizji","",
            "Relacje mają źródła w założeniach. Warunkowa relacja precedes jest aktywna dopiero po wyprowadzeniu jej warunku. "
            "Wniosek z przynajmniej jednym zachowanym uzasadnieniem pozostaje dostępny. W sprzecznym kandydacie "
            "pokazujemy wyniki propagacji z konfliktem, bez zasady eksplozji i bez nazywania ich klasycznymi konsekwencjami sprzecznej teorii.",""]
    for s in snapshot["scaffolds"]:
        report += [f"### {s['id']}: {s['title']}","",f"![{s['title']}](diagrams/{s['id']}.png)",""]
    report += ["## Interpretacja i ograniczenia","",
               "To kontrolowane przykłady z jawnie ustalonymi wzorcami, nie estymacja skuteczności na rzeczywistych zamówieniach. "
               "Niezwiązane wnioski mają niezależne uzasadnienia wskazane w danych. Ich zachowanie sprawdza poprawność rewizji, "
               "ale nie dowodzi zachowania dowolnej wiedzy w innych domenach. Nie wykonujemy testów istotności ani sztucznych powtórzeń.","",
               "Poprzedni pilot phi3:mini nie testował naprawy grafów: wszystkie kroki M1/M2 odrzucono przed generowaniem maszyny, "
               "a przypadki Z zatrzymały się na budowie scaffoldu. Tych wyników nie porównujemy liczbowo z niniejszym eksperymentem.","",
               "## Odtwarzalność","",f"Fingerprint: `{config['fingerprint']}`. Dane i wzorce pochodzą ze snapshotu; "
               "wznowienie wymaga zgodności kodu, danych i konfiguracji. Analiza nie potrzebuje oryginalnego katalogu danych ani Ollamy.",""]
    plot_system(snapshot["system"], out)
    plot_outcomes(values, out)
    plot_cost(values, snapshot, out)
    plot_scaffolds(snapshot, records, out)
    (out/"report.md").write_text("\n".join(report),encoding="utf-8")
    print(f"Raport: {out/'report.md'} ({len(records)}/60 wyników)")
    return values
