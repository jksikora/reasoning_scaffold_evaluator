import json
from pathlib import Path
from unittest.mock import Mock

from src import guided
from src.change_task import load_data, edge_tuple
from src.web import Demo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/orders_revision"


def test_public_procedures_match_held_out_gold_and_reject_historical_failures():
    data = load_data(DATA)
    scaffolds = {s["id"]: s for s in data["scaffolds"]}
    for case in data["cases"]:
        scaffold = scaffolds[case["scaffold"]]
        for policy in ("append_detect", "minimal_repair"):
            prepared = guided.prepare(data["system"], scaffold, case["change"]["statement"], policy,
                                      data["procedures"][scaffold["id"]])
            effects = data["fsm_gold"][case["id"]] if prepared["directive"]["decision"] == "apply" else {"add": [], "remove": []}
            answer = {**prepared["directive"], **{k: [dict(zip(("from", "event", "guard", "to"), e)) for e in effects[k]] for k in ("add", "remove")}}
            assert not guided.validate(data["system"], prepared, json.dumps(answer))
            prior = ROOT / "results/gemma_revised_full/trials" / f"{case['id']}.graph_revised.{policy}.0.json"
            if prior.exists():
                record = json.loads(prior.read_text())
                if not record["metrics"]["success"]:
                    assert guided.validate(data["system"], prepared, record["call"]["text"])


def test_retry_and_reject_then_show_base():
    demo = Demo(DATA, ROOT / "results")
    case = demo.cases["S05_compatible"]
    backend = Mock()
    wrong = {"conflict": "compatible", "decision": "apply", "retract": [], "add": [], "remove": []}
    correct = {**wrong, "add": [{"from": "Packed", "event": "pack", "guard": None, "to": "Preparing"}]}
    backend.chat.side_effect = [{"text": json.dumps(x)} for x in (wrong, correct)]
    result = demo.preview(case, "minimal_repair", "Kontrola paczki", backend)
    assert len(result["attempts"]) == 2 and result["attempts"][0]["errors"]
    assert not result["attempts"][1]["errors"]
    assert edge_tuple(correct["add"][0]) in {edge_tuple(e) for e in result["approved_machine"]["transitions"]}
    backend.chat.side_effect = [{"text": json.dumps(wrong)}] * 2
    rejected = demo.preview(case, "minimal_repair", "Kontrola paczki", backend)
    assert rejected["attempts"][-1]["errors"]
    assert rejected["approved_machine"] == demo.data["system"]["model"]


def test_interpretation_checks_and_independent_trials():
    demo = Demo(DATA, ROOT / "results")
    backend = Mock()
    answer = {"status": "recognized", "intent": 2, "message": "Pobranie"}
    backend.chat.return_value = {"text": json.dumps(answer)}
    assert demo.interpret("Chcę pobranie", backend)["status"] == "recognized"
    case = demo.case_for(demo.interpret("Chcę pobranie", backend))
    assert demo.preview(case, "minimal_repair")["directive"]["retract"] == ["A2"]
    assert demo.preview(case, "append_detect")["directive"]["decision"] == "pending"
    backend.chat.return_value = {"text": json.dumps({**answer, "intent": 500})}
    assert demo.interpret("Coś innego", backend)["status"] == "ambiguous"
    assert demo.preview(demo.cases["S01_required"], "minimal_repair", backend=backend)["attempts"] == []


def test_paraphrases_cover_each_case():
    from collections import Counter
    examples = json.loads((DATA / "paraphrases.json").read_text())
    data = load_data(DATA)
    counts = Counter(e["expected_case"] for e in examples if e["expected_status"] == "recognized")
    assert counts == {case["id"]: 3 for case in data["cases"]}
    assert {e["expected_status"] for e in examples} == {"recognized", "ambiguous", "unsupported"}
