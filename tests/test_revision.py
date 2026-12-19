"""Rewizja: niezależny model boolowski, enumeracja minimów i pełny przebieg."""
import copy
from functools import lru_cache
import itertools
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys

import pytest

from src import experiment, revision as rev, revision_data

DATA = Path('data/orders_revision')


@pytest.fixture(scope='module')
def snapshot():
    return revision_data.load_dataset(DATA)


@lru_cache(maxsize=None)
def clause_models(encoded, nodes):
    """Maska wszystkich wartościowań spełniających klauzulę, bez propagacji produkcyjnej."""
    statement = json.loads(encoded)
    indices = {n:i for i,n in enumerate(nodes)}
    models = 0
    for world in range(1 << len(nodes)):
        truth = lambda n: bool(world & (1 << indices[n]))
        kind = statement['type']
        if kind == 'fact':
            valid = truth(statement['node']) == statement['value']
        elif kind == 'requires':
            valid = not truth(statement['from']) or truth(statement['to'])
        elif kind == 'excludes':
            valid = not (truth(statement['from']) and truth(statement['to']))
        else:
            valid = True
        if valid:
            models |= 1 << world
    return models


def independent_satisfiable(assumptions, nodes):
    """Enumeracja wartościowań + sortowanie topologiczne aktywnej kolejności."""
    nodes = tuple(sorted(nodes))
    indices = {n:i for i,n in enumerate(nodes)}
    possible = (1 << (1 << len(nodes))) - 1
    order = []
    for a in assumptions:
        st = a['statement']
        possible &= clause_models(json.dumps(st, sort_keys=True), nodes)
        if st['type'] == 'precedes':
            order.append(st)
    checked = {}
    while possible:
        first = possible & -possible
        world = first.bit_length() - 1
        possible -= first
        edges = tuple(sorted((e['from'], e['to']) for e in order
                             if not e.get('when') or world & (1 << indices[e['when']])))
        if edges not in checked:
            pending = set(nodes)
            while pending:
                roots = {n for n in pending if not any(dst == n and src in pending for src,dst in edges)}
                if not roots:
                    break
                pending -= roots
            checked[edges] = not pending
        if checked[edges]:
            return True
    return False


def independent_optima(assumptions, nodes):
    ids = sorted(a['id'] for a in assumptions if a['status'] == 'inferred')
    valid = []
    for size in range(len(ids)+1):
        for removed in itertools.combinations(ids,size):
            if independent_satisfiable([a for a in assumptions if a['id'] not in removed],nodes):
                valid.append(list(removed))
    if not valid:
        return None
    cost = min(map(len, valid))
    return [r for r in valid if len(r) == cost]


def independent_cores(assumptions, nodes):
    cores = []
    for size in range(1,len(assumptions)+1):
        for selected in itertools.combinations(assumptions,size):
            ids = frozenset(a['id'] for a in selected)
            if any(previous <= ids for previous in cores):
                continue
            if not independent_satisfiable(selected,nodes):
                cores.append(ids)
    return set(cores)


def test_shared_system_and_all_hand_authored_oracles(snapshot):
    revision_data.validate(snapshot)
    system = snapshot['system']
    assert len(system['vocabulary']['states']) == 18
    assert len(system['vocabulary']['events']) == 15
    assert len(system['model']['transitions']) == 60
    assert len(snapshot['scaffolds']) == 10 and len(snapshot['cases']) == 30
    scaffolds = {s['id']:s for s in snapshot['scaffolds']}
    for case in snapshot['cases']:
        scaffold = scaffolds[case['scaffold']]
        assumptions = scaffold['assumptions'] + [case['change']]
        gold = snapshot['gold'][case['id']]
        optima = independent_optima(assumptions, scaffold['nodes'])
        assert optima == gold['optimal_repairs'], case['id']
        assert independent_cores(assumptions,scaffold['nodes']) == {
            frozenset(core) for core in gold['conflict_cores']}, case['id']
        assert rev.find_repairs(assumptions) == optima
        assert rev.evaluate(assumptions)['consistent'] == independent_satisfiable(assumptions,scaffold['nodes'])


def test_authoring_script_has_no_dependency_on_tested_solver(snapshot):
    # Wzorce są specyfikacją wejściową, nie wynikiem wywołania find_repairs.
    import runpy
    authored = runpy.run_path('scripts/build_revision_dataset.py')['build']()
    assert authored == snapshot
    text = Path('scripts/build_revision_dataset.py').read_text()
    assert 'from src' not in text and 'import src' not in text


def test_all_cases_both_variants_and_no_input_mutation(snapshot):
    previous = copy.deepcopy(snapshot)
    scaffolds = {s['id']:s for s in snapshot['scaffolds']}
    for case in snapshot['cases']:
        scaffold = scaffolds[case['scaffold']]
        gold = snapshot['gold'][case['id']]
        for variant in rev.VARIANTS:
            result = rev.update(scaffold,case['change'],variant)
            scored = rev.score(scaffold,case,gold,result)
            assert scored['detection_correct'] and scored['classification_correct'] and scored['localization_correct']
            assert scored['requirements_preserved'] and scored['approved_consistent']
            assert scored['unaffected_preservation'] == 1
            assert result['candidate_before']['R'] == rev.project_relations(scaffold['assumptions'])
            if variant == 'minimal_repair':
                assert scored['gold_outcome_correct'] and scored['all_optima_correct']
                assert result['change_accepted'] == (case['kind'] != 'required')
                if case['kind'] == 'inferred':
                    assert scored['changed_relations'] >= 1
                    assert scored['optimality_gap'] == 0
            elif case['kind'] != 'compatible':
                assert not scored['candidate_consistent_after']
                assert result['approved']['A'] == scaffold['assumptions']
                assert result['repair_cost'] is None
                assert result['candidate_after']['R'] == result['candidate_before']['R']
    assert snapshot == previous


def test_alternative_supports_and_nonminimal_solution(snapshot):
    scaffolds = {s['id']:s for s in snapshot['scaffolds']}
    s = scaffolds['S08']
    output = rev.evaluate(s['assumptions'])
    key = rev.fact_key('return_allowed')
    assert output['conclusions'][key] == [['A1','A2','A3'],['A1','A4','A5']]
    still = rev.evaluate([a for a in s['assumptions'] if a['id'] != 'A2'])
    assert still['conclusions'][key] == [['A1','A4','A5']]
    case = next(c for c in snapshot['cases'] if c['id'] == 'S09_inferred')
    result = rev.update(scaffolds['S09'],case['change'],'minimal_repair')
    assert result['optimal_repairs'] == [['A2']]  # [A3,A4] jest naprawą, lecz nie minimalną.


def test_unforced_requires_conflict_is_not_global_inconsistency():
    assumptions = [
        {'id':'A1','status':'required','statement':{'type':'requires','from':'x','to':'y'}},
        {'id':'A2','status':'required','statement':{'type':'excludes','from':'x','to':'y'}}]
    assert rev.evaluate(assumptions)['consistent']
    assumptions.append({'id':'A3','status':'required','statement':{'type':'fact','node':'x','value':True}})
    assert not rev.evaluate(assumptions)['consistent']
    assert rev.find_repairs(assumptions) is None


def test_conditional_ordering_only_activates_when_proven(snapshot):
    s = next(s for s in snapshot['scaffolds'] if s['id']=='S05')
    case = next(c for c in snapshot['cases'] if c['id']=='S05_inferred')
    assert rev.evaluate(s['assumptions'])['consistent']
    active = rev.evaluate(s['assumptions']+[case['change']])
    assert not active['consistent']
    assert active['conflicts'][0]['kind']=='ordering_cycle'
    assert set(active['conflicts'][0]['assumption_ids'])=={'A1','A2',case['change']['id']}


def test_small_random_graphs_against_independent_truth_tables():
    rng = random.Random(147)
    nodes = ['x','y','z','t']
    for _ in range(70):
        assumptions = []
        for i in range(7):
            kind = rng.choice(['fact','requires','excludes','precedes'])
            if kind=='fact':
                st={'type':kind,'node':rng.choice(nodes),'value':rng.choice([True,False])}
            else:
                st={'type':kind,'from':rng.choice(nodes),'to':rng.choice(nodes)}
                if kind=='precedes' and rng.random()<.5:
                    st['when']=rng.choice(nodes)
            assumptions.append({'id':f'A{i}','status':'inferred' if i%2 else 'required','statement':st})
        evaluated = rev.evaluate(assumptions)
        assert evaluated['consistent']==independent_satisfiable(assumptions,nodes)
        assert rev.find_repairs(assumptions)==independent_optima(assumptions,nodes)
        assert {frozenset(c['assumption_ids']) for c in evaluated['conflicts']} == independent_cores(assumptions,nodes)


@pytest.mark.parametrize('bad', ['node','status','duplicate','no_case','hard_removal','oracle_cost'])
def test_invalid_dataset_rejected(snapshot,bad):
    broken=copy.deepcopy(snapshot)
    if bad=='node': broken['scaffolds'][0]['nodes'][0]='unknown'
    elif bad=='status': broken['scaffolds'][0]['assumptions'][0]['status']='maybe'
    elif bad=='duplicate': broken['scaffolds'][0]['assumptions'][1]['id']='A1'
    elif bad=='no_case': broken['cases'].pop()
    elif bad=='hard_removal': broken['gold']['S01_inferred']['optimal_repairs']=[['A1']]
    else: broken['gold']['S01_inferred']['minimum_cost']=2
    with pytest.raises(ValueError):
        revision_data.validate(broken)


def test_invalid_data_does_not_create_output(snapshot,tmp_path):
    broken=copy.deepcopy(snapshot)
    broken['system']['model']['transitions'].pop()
    data=tmp_path/'data'; data.mkdir()
    for key,value in broken.items():
        (data/f'{key}.json').write_text(json.dumps(value))
    out=tmp_path/'results'
    with pytest.raises(ValueError): rev.run(data,out)
    assert not out.exists()


def test_revision_import_does_not_load_ollama():
    subprocess.run([sys.executable,'-c',"import sys; import src.revision; assert 'ollama' not in sys.modules"],check=True)


def test_complete_run_resume_portability_and_partial_report(tmp_path,monkeypatch):
    from src import revision_analysis as charts
    out=tmp_path/'revision'
    rev.run(DATA,out)
    records=rev.read_records(out)
    assert len(records)==60
    assert len(list((out/'diagrams').glob('*.png')))==10
    assert len(list(out.glob('plot_*.png')))==3
    assert all(r['metrics']['gold_outcome_correct'] for r in records.values() if r['variant']=='minimal_repair')
    before={n:(out/n).read_bytes() for n in ('config.json','dataset_snapshot.json','revision.jsonl')}
    # Kolejne sprawdzenia dotyczą I/O, nie ponownego renderowania identycznych diagramów.
    for name in ('plot_system','plot_outcomes','plot_cost','plot_scaffolds'):
        monkeypatch.setattr(charts,name,lambda *a,**kw: None)
    rev.run(DATA,out)
    assert before=={n:(out/n).read_bytes() for n in before}
    log=out/'revision.jsonl'
    lines=log.read_text().splitlines()
    log.write_text('\n'.join(lines[:-1])+'\n')
    rev.run(DATA,out)
    assert len(rev.read_records(out))==60
    assert (out/'revision.jsonl').read_bytes()==before['revision.jsonl']
    moved=tmp_path/'moved'; shutil.move(str(out),moved)
    monkeypatch.setattr(revision_data,'load_dataset',lambda *a: (_ for _ in ()).throw(AssertionError('snapshot wymagany')))
    charts.analyze(moved)
    assert 'KOMPLETNY' in (moved/'report.md').read_text()
    log=moved/'revision.jsonl'; log.write_text('\n'.join(log.read_text().splitlines()[:-1])+'\n')
    charts.analyze(moved)
    report=(moved/'report.md').read_text()
    assert 'NIEPEŁNY' in report and '59/60' in report


def test_changed_source_blocks_resume_without_mutation(tmp_path,monkeypatch):
    from src import revision_analysis
    monkeypatch.setattr(revision_analysis,'analyze',lambda out: None)
    rev.run(DATA,tmp_path)
    before={p.name:p.read_bytes() for p in tmp_path.iterdir()}
    monkeypatch.setattr(experiment,'source_hashes',lambda: {'changed':'source'})
    with pytest.raises(ValueError,match='nowego katalogu'):
        rev.run(DATA,tmp_path)
    assert before=={p.name:p.read_bytes() for p in tmp_path.iterdir()}


def test_duplicate_or_broken_log_cannot_be_silently_resumed(tmp_path):
    log=tmp_path/'revision.jsonl'
    row=json.dumps({'case':'S01_compatible','variant':'append_detect'})+'\n'
    log.write_text(row+row)
    with pytest.raises(ValueError,match='Powtórzony'):
        rev.read_records(tmp_path)
    log.write_text(row+'{"case":')
    with pytest.raises(ValueError,match='Uszkodzony'):
        rev.read_records(tmp_path)


def test_new_fact_cannot_be_retracted_or_overwrite_existing_assumption(snapshot):
    scaffold = snapshot['scaffolds'][0]
    change = copy.deepcopy(snapshot['cases'][0]['change'])
    change['status'] = 'inferred'
    with pytest.raises(ValueError,match='chronionym'):
        rev.update(scaffold,change,'minimal_repair')
    change['status'] = 'required'; change['id'] = 'A1'
    with pytest.raises(ValueError,match='nieużywanego'):
        rev.update(scaffold,change,'minimal_repair')


def test_compatible_changes_propagate_new_effect_without_graph_edits(snapshot):
    for case in snapshot['cases']:
        if case['kind'] != 'compatible':
            continue
        scaffold = next(s for s in snapshot['scaffolds'] if s['id']==case['scaffold'])
        effect = case['change']['statement']['node'] + '_queued'
        assert rev.fact_key(effect) not in rev.evaluate(scaffold['assumptions'])['conclusions']
        for variant in rev.VARIANTS:
            result = rev.update(scaffold,case['change'],variant)
            assert rev.holds(rev.fact_key(effect),result['approved']['D'])
            assert result['repair_cost']==0 and result['removed']==[]
            assert result['approved']['R']==rev.project_relations(scaffold['assumptions'])
