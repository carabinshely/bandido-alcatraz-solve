"""Verify a single public decision for each frozen experimental policy; no draws."""
import hashlib
import importlib.machinery
import importlib.util
import json
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from random import Random

from replay import ROOT, SnapshotParser
from bandido_alcatraz.physical_deck import load_real_deck
from bandido_alcatraz.rules import is_equipment_ready
from bandido_alcatraz.strategy import preview_move_without_draw, move_features, score_features
from bandido_alcatraz.worker32.evidence import canonical, move, observation
from bandido_alcatraz.worker32.inputs import accepted_cards, reconstruct

HERE = Path(__file__).resolve().parent


def load_policy(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


def replay_recent():
    inputs = HERE / 'inputs' if (HERE / 'inputs').exists() else HERE
    studies = json.loads((inputs / 'recent-research.json').read_text(encoding='utf-8'))['studies']
    snapshots = json.loads((inputs / 'recent-examples.json').read_text(encoding='utf-8'))
    code = inputs / 'research-code'
    for study in studies:
        for filename,sha in study.get('dependencies_sha256',{}).items():
            if hashlib.sha256((code / filename).read_bytes()).hexdigest() != sha:
                raise ValueError('Frozen dependency checksum mismatch: ' + filename)
    with TemporaryDirectory() as folder:
        scratch = Path(folder)
        for source in code.glob('*.py.txt'):
            (scratch / source.name.removesuffix('.txt')).write_bytes(source.read_bytes())
        frozen_deck = code / 'canonical-deck-v1.json.txt'
        if frozen_deck.exists():
            path = scratch / 'local-paired57-source/data/deck-v1.json'
            path.parent.mkdir(parents=True)
            path.write_bytes(frozen_deck.read_bytes())
        return replay_loaded(studies,snapshots,code,scratch)


def replay_loaded(studies,snapshots,code,scratch):
    baseline_path = code / 'local92_catalog_baseline.py.txt'
    baseline_hash = hashlib.sha256(baseline_path.read_bytes()).hexdigest()
    control_hashes = {None:baseline_hash,129:next(s['policy_sha256'] for s in studies if s['number']==129)}
    if any(s['control_policy_sha256'] != control_hashes[s.get('control_number')] for s in studies):
        raise ValueError('Frozen baseline checksum mismatch')
    baseline_module = load_policy('local92_catalog_baseline',scratch / 'local92_catalog_baseline.py')
    deck = load_real_deck(ROOT / 'data')
    result = {}
    for study in studies:
        number = study['number']
        snapshot = snapshots[str(number)]
        if hashlib.sha256(canonical(snapshot['original'])).hexdigest() != snapshot['source_snapshot_sha256']:
            raise ValueError('Public example checksum mismatch')
        source = code / study['code_file']
        if hashlib.sha256(source.read_bytes()).hexdigest() != study['policy_sha256']:
            raise ValueError('Frozen policy checksum mismatch')
        module = load_policy('guide_policy_' + str(number), scratch / study['code_file'].removesuffix('.txt'))
        if number == 129:
            sys.modules['local129_port_cleanup_policy'] = module
        policy = getattr(module, study['class_name'])(deck.ordinary_cards, deck.exit_card)
        for key, value in snapshot['state_before'].items():
            if getattr(policy, key) != value:
                raise ValueError('Unexpected policy entry state')
        obs = reconstruct(snapshot['original'], accepted_cards(ROOT / 'data'), SnapshotParser)
        before = canonical(observation(obs))
        chosen = policy.choose(obs, Random(0))
        control_class = sys.modules['guide_policy_129'].JointCleanupPolicy if study.get('control_number') == 129 else baseline_module.CatalogSupportPolicy
        baseline = control_class(deck.ordinary_cards,deck.exit_card)
        anchor = baseline.choose(obs, Random(0))
        catalog_anchor = baseline_module.CatalogSupportPolicy(deck.ordinary_cards,deck.exit_card).choose(obs,Random(0)) if study.get('control_number') else anchor
        assert chosen in obs.legal_moves() and anchor in obs.legal_moves()
        assert before == canonical(observation(obs))
        after = preview_move_without_draw(obs, chosen).successor
        other = preview_move_without_draw(obs, anchor).successor
        if number == 110:
            active = bool(policy.completed_comparisons and policy.planning_evidence.get('selected_exit'))
            diagnostics = policy.planning_evidence
        elif number == 113:
            active = obs.exit_placed and is_equipment_ready(obs.raincoats, obs.ropes)
            diagnostics = dict(branch='post-exit-closure')
        else:
            active = policy.last['status'] == 'EVALUATED'
            diagnostics = policy.last
            if number == 129:
                diagnostics['relaxed_anchor_certificate'] = sys.modules['guide_policy_127'].graph_certificate(other.board)
            if number == 131:
                diagnostics['control_port_L'] = sys.modules['guide_policy_129'].graph_certificate(other.board)['L']
                diagnostics['control_TT_L'] = policy.tt_bound.certificate(other.board)['L']
                diagnostics['selected_port_L'] = sys.modules['guide_policy_129'].graph_certificate(after.board)['L']
            if number == 133:
                diagnostics['tie_break_eligible'] = baseline.last['status'] == 'EVALUATED' and baseline.last['chosen'] != baseline.last['catalog']
        assert active, f'Example does not demonstrate branch {number}'
        result[str(number)] = dict(
            number=number, adopted=False, policy_sha256=study['policy_sha256'],
            **{'class': study['class_name']}, rng_seed=0, state_before=snapshot['state_before'],
            provenance={k:v for k,v in snapshot.items() if k != 'original'},
            control_policy_sha256=study['control_policy_sha256'],control_number=study.get('control_number'),
            example=dict(kind='recalculated-public-position', game_seed=snapshot['game_seed'],
                decision=snapshot['decision'], original=snapshot['original'], move=move(chosen),
                baseline_move=move(anchor), after=observation(after.observation()),
                baseline_after=observation(other.observation()), open=after.board.open_tunnels,
                water=after.board.visible_water_cells, baseline_open=other.board.open_tunnels,
                baseline_water=other.board.visible_water_cells, input_unchanged=True, legal=True,
                branch_active=active, differs_from_catalog=chosen != catalog_anchor,
                control_number=study.get('control_number'),differs_from_control=chosen != anchor,
                v4_score=score_features(move_features(obs, chosen), policy.weights),
                baseline_v4_score=score_features(move_features(obs, anchor), policy.weights),
                diagnostics=diagnostics))
    return result


if __name__ == '__main__':
    rows = replay_recent()
    for number, row in rows.items():
        print(number, row['example']['move'], 'control:', row['example']['baseline_move'])
    print(f'PASS: {len(rows)} legal active-branch public decisions; input unchanged; RNG=0; no draws.')
