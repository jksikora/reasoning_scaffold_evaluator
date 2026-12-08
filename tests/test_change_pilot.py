"""Regresje protokołu, niezależnych wzorców i rzeczywistej ścieżki zapisu prób."""
import copy
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from src import change_pilot as pilot, change_report, change_task as task, model
from src.change_score import assess, expected_decision

DATA = Path(__file__).resolve().parents[1] / "data" / "orders_revision"


@pytest.fixture(scope="module")
def data():
    return task.load_data(DATA)


def grade(data, case, policy, answer):
    scaffold = next(s for s in data["scaffolds"] if s["id"] == case["scaffold"])
    return assess(data["system"], scaffold, case, policy, data["gold"][case["id"]],
                  data["fsm_gold"][case["id"]], json.dumps(answer))


def answer_for(kind, policy, retract, patch):
    decision = "escalate" if kind == "required" else "apply"
    if kind == "inferred" and policy == "append_detect":
        decision = "pending"
    return {"decision": decision, "conflict": kind, "retract": retract if decision == "apply" else [],
            **{k: [dict(zip(task.EDGE_FIELDS, t)) for t in patch[k]] if decision == "apply" else []
               for k in ("add", "remove")}}


def test_predeclared_answers_every_policy_every_optimum(data):
    for case in data["cases"]:
        ident = case["id"]
        for policy in task.POLICIES:
            for removed in data["gold"][ident]["optimal_repairs"] or [[]]:
                answer = answer_for(case["kind"], policy, removed, data["fsm_gold"][ident])
                result = grade(data, case, policy, answer)
                assert result["metrics"]["success"], (ident, policy, removed, result["errors"])
                m = result["metrics"]
                assert m["candidate_consistent"] == (answer["decision"] == "apply")
                assert m["change_committed"] == (answer["decision"] == "apply")
                assert m["approved_consistent"] and m["unaffected_preserved"] == m["unaffected_total"]
                assert m["unknown_symbols"] == m["regressions"] == m["hallucinated_transitions"] == 0
                fsm = result["approved_machine"]
                if answer["decision"] == "apply":
                    assert m["changed_transitions"] > 0
                    assert model.transitions(fsm) != model.transitions(data["system"]["model"])
                else:
                    assert fsm == data["system"]["model"]


def test_prompts_equivalent_inputs_no_post_change_or_gold(data):
    original = copy.deepcopy(data)
    for case in data["cases"]:
        scaffold = next(s for s in data["scaffolds"] if s["id"] == case["scaffold"])
        spec = data["requests"][scaffold["id"]]
        for policy in task.POLICIES:
            prompts = [pilot.prompt_for(data, case, c, policy)[1] for c in task.CONTEXTS]
            for prompt in prompts:
                assert spec["tickets"][case["kind"]] in prompt and task.compact(case["change"]["statement"]) in prompt
                assert all(a["id"] in prompt for a in scaffold["assumptions"])
                assert case["id"] not in prompt and case["change"]["id"] not in prompt
                for field in ("conflict_cores", "optimal_repairs", "expected_kind", "unaffected_queries"):
                    assert field not in prompt
            marker = "Użyj tych wartości w odpowiedzi: "
            assert marker not in prompts[0] and marker not in prompts[1]
            directive = json.loads(prompts[2].split(marker)[1].splitlines()[0])
            assert directive["conflict"] == case["kind"]
            assert directive["decision"] == expected_decision(case["kind"], policy)
            if directive["decision"] == "apply":
                assert directive["retract"] in data["gold"][case["id"]]["optimal_repairs"]
            else:
                assert directive["retract"] == []
            assert prompts[0].split("requires przenosi")[1] == prompts[1].split("requires przenosi")[1]
            assert "Wnioski grafu PRZED" in prompts[1] and "Wnioski grafu PRZED" not in prompts[0]
    assert data == original


def test_hallucination_regression_wrong_repair_and_malformed(data):
    case = next(c for c in data["cases"] if c["id"] == "S08_inferred")
    answer = answer_for("inferred", "minimal_repair", ["A2", "A4"], data["fsm_gold"][case["id"]])
    answer["remove"].append(data["system"]["model"]["transitions"][0])
    answer["add"].append({"from": "Invented", "event": "pay", "guard": None, "to": "Paid"})
    r = grade(data, case, "minimal_repair", answer)
    assert r["metrics"]["graph_correct"] and not r["metrics"]["success"]
    assert r["metrics"]["regressions"] == r["metrics"]["hallucinated_transitions"] == r["metrics"]["unknown_symbols"] == 1
    assert r["errors"] and r["approved_machine"] == data["system"]["model"]
    answer = answer_for("inferred", "minimal_repair", ["A2", "A3", "A4"], data["fsm_gold"][case["id"]])
    r = grade(data, case, "minimal_repair", answer)
    assert r["metrics"]["candidate_consistent"] and r["metrics"]["fsm_correct"] and not r["metrics"]["success"]
    assert r["metrics"]["minimum_cost"] == 2 and r["metrics"]["repair_cost"] == 3
    for retract in (["A2", "DELTA"], ["A2", "A90", "A4"], ["A2", "A2", "A4"]):
        answer["retract"] = retract
        r = grade(data, case, "minimal_repair", answer)
        assert not r["metrics"]["success"] and not r["metrics"]["change_committed"]
    r = grade(data, case, "minimal_repair", {})
    assert not r["metrics"]["parsed"] and not r["metrics"]["success"]


def test_escalation_is_not_free_success(data):
    for case in data["cases"][:3]:
        answer = {"conflict": "required", "decision": "escalate", "add": [], "remove": [], "retract": []}
        r = grade(data, case, "minimal_repair", answer)
        assert r["metrics"]["success"] == (case["kind"] == "required")
        assert r["metrics"]["change_committed"] is False
        answer["remove"] = data["system"]["model"]["transitions"][:1]
        r = grade(data, case, "minimal_repair", answer)
        assert not r["metrics"]["success"] and r["errors"]


def test_runner_atomic_resume_and_offline_report(tmp_path, monkeypatch):
    backend = Mock()
    backend.model_info.return_value = {"model": "test-double", "digest": "test"}
    invalid = {"text": "truncated", "done_reason": "length", "prompt_tokens": 70, "output_tokens": 10, "seconds": .01}
    backend.chat.side_effect = [invalid, ConnectionError("odłączono")]
    out = tmp_path / "run"
    with pytest.raises(ConnectionError):
        pilot.run(DATA, out, ["S01"], backend=backend)
    assert len(list((out / "trials").glob("*.json"))) == 1
    change_report.analyze(out)
    assert "1/18 odpowiedzi" in (out / "report.md").read_text()
    backend.chat.side_effect = None
    backend.chat.return_value = invalid
    pilot.run(DATA, out, ["S01"], backend=backend)
    assert backend.chat.call_count == 19
    assert all(c.kwargs == {"seed": 17} for c in backend.chat.call_args_list)
    assert all(c.args[1] == task.ANSWER_SCHEMA for c in backend.chat.call_args_list)
    pilot.run(DATA, out, ["S01"], backend=backend)
    assert backend.chat.call_count == 19
    assert "18/18 odpowiedzi" in (out / "report.md").read_text()
    assert len((out / "cases.csv").read_text().splitlines()) == 19
    with pytest.raises(ValueError, match="zmieniły"):
        pilot.run(DATA, out, ["S01"], seed=99, backend=backend)
    with pytest.raises(ValueError, match="Sprawdź"):
        pilot.run(DATA, tmp_path / "invalid", ["S11"], backend=backend)
    assert not (tmp_path / "invalid").exists()
    monkeypatch.setattr(pilot, "load_data", lambda *args: pytest.fail("raport ma używać snapshotu"))
    artifact = next((out / "trials").glob("*.json"))
    record = json.loads(artifact.read_text())
    record["metrics"]["success"] = True
    artifact.write_text(json.dumps(record))
    change_report.analyze(out)
    assert "True" not in (out / "cases.csv").read_text()
    assert (out / "outcomes.png").stat().st_size > 1000


def test_invalid_fsm_oracle_preflight(data):
    broken = copy.deepcopy(data)
    broken["fsm_gold"]["S01_inferred"]["add"][0][0] = "Nowhere"
    with pytest.raises(ValueError, match="FSM"):
        task.validate(broken)


def test_valid_but_unrequested_fsm_edit_is_counted_even_if_committed(data):
    case = data["cases"][0]
    answer = answer_for("compatible", "minimal_repair", [], data["fsm_gold"][case["id"]])
    answer["add"].append({"from": "Shipped", "event": "cancel", "guard": None, "to": "Cancelled"})
    result = grade(data, case, "minimal_repair", answer)
    m = result["metrics"]
    assert m["change_committed"] and m["unknown_symbols"] == 0
    assert m["graph_correct"] and not m["fsm_correct"] and not m["success"]
    assert m["hallucinated_transitions"] == 1 and m["regressions"] == 0


def test_all_180_arms_and_matching_repetitions(data):
    config = {"scaffolds": [s["id"] for s in data["scaffolds"]], "reps": 2, "contexts": task.CONTEXTS, "policies": task.POLICIES}
    plan = list(pilot.trials(config, data))
    assert len({pilot.trial_key(*trial) for trial in plan}) == 360
    for case in data["cases"]:
        by_rep = [[(context, policy) for c, context, policy, i in plan if c == case and i == rep] for rep in (0, 1)]
        assert set(by_rep[0]) == set(by_rep[1]) == {(c, p) for c in task.CONTEXTS for p in task.POLICIES}
        assert by_rep[0][0] != by_rep[1][0]
