"""Import completed public-facing evidence only; never run scientific games."""
import base64
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PRIVATE = HERE.parent / 'var/orchestrator'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(name):
    return json.loads((PRIVATE / name).read_text(encoding='utf-8'))


def main():
    target = HERE / 'inputs/research-code'
    recent_path = HERE / 'inputs/recent-research.json'
    recent = json.loads(recent_path.read_text(encoding='utf-8'))
    snapshots_path = HERE / 'inputs/recent-examples.json'
    snapshots = json.loads(snapshots_path.read_text(encoding='utf-8'))
    additions = {
        131: ('local131-tt-cleanup-policy.py', 'Проверять форму карты между целями'),
        133: ('local133_strict_cleanup_tiebreak_policy.py', 'При равной работе оставлять меньше целей'),
    }
    controls = {s['number']:s for s in recent['studies']}
    for number,(policy_file,name) in additions.items():
        summary_name = f'local{number}-b1-summary-20261125.json'
        summary_bytes = (PRIVATE / summary_name).read_bytes()
        summary = json.loads(summary_bytes)
        receipt = read(f'local{number}-b1-actual-provider-readback-20261125.json')
        packet = base64.b64decode((PRIVATE / f'local{number}-b1-canonical-readback-20261125.b64').read_bytes(), validate=False)
        assert digest(packet) == receipt['zip_sha256']
        freeze = read(f'local{number}-full-effective-review-freeze-20261125.json')['hashes']
        assert summary['wins_candidate'] == summary['both_win'] + summary['only_candidate_win']
        assert summary['wins_control'] == summary['both_win'] + summary['only_control_win']
        assert summary['pairs'] == sum(summary[k] for k in ('both_win','neither_win','only_candidate_win','only_control_win'))
        assert summary['action_differing_pairs'] == 0
        dependencies = [policy_file]
        if number == 131:
            dependencies += ['local131-tt-target-bound.py','local128-independent-check.py','local130-selector.py']
        with ZipFile(io.BytesIO(packet)) as archive:
            archived_summary = archive.read('control/' + summary_name)
            archived = json.loads(archived_summary)
            for key in ('study_id','pairs','wins_candidate','wins_control','both_win','neither_win','only_candidate_win','only_control_win','policy_sha256','action_differing_pairs'):
                assert archived[key] == summary[key],key
            for filename in dependencies:
                raw = archive.read('control/' + filename)
                assert digest(raw) == freeze[filename],filename
                assert raw == (PRIVATE / filename).read_bytes(),filename
                (target / (filename + '.txt')).write_bytes(raw)
            assert digest(archive.read('control/' + policy_file)) == summary['policy_sha256']
            if number == 131:
                deck = archive.read('source/data/deck-v1.json')
                assert digest(deck) == 'ed399db69ee50b82fe3ccbe1d6b2f7ab642dc3384f01eb3236100439bfc0fdfb'
                (target / 'canonical-deck-v1.json.txt').write_bytes(deck)
            candidates = []
            for member in archive.namelist():
                if not member.endswith('-candidate.json'):
                    continue
                raw = archive.read(member)
                game = json.loads(raw)
                assert game['candidate_policy_sha256'] == summary['policy_sha256']
                assert game['control_policy_sha256'] == controls[129]['policy_sha256']
                for context in game.get('observer_contexts',[]):
                    if not any(m == context['catalog'] and support > 0 for m,support in context['contenders']):
                        continue
                    candidates.append((len(context['public']['board']['cells']),game['seed'],context['call_index'],member,raw,context['public']))
            # A small recorded eligible position; agreement with 129 is an honest walkthrough.
            _,seed,call,member,raw,public = min(candidates,key=lambda r:r[:3])
            source_packet = packet
            kind = 'completed-cohort-public-observer-context'
            if number == 131:
                witness = read('local130-result-20261106.json')['first_primary_choice_change']
                source_packet = base64.b64decode((PRIVATE/'local129-b1-canonical-readback-20261106.b64').read_bytes())
                assert digest(source_packet) == read('local129-b1-canonical-whole-20261106.json')['sha256']
                seed,call = witness['seed'],witness['call_index']
                member = f'evidence/s{seed}-candidate.json'
                with ZipFile(io.BytesIO(source_packet)) as original:
                    raw = original.read(member)
                assert digest(raw) == witness['input_sha256']
                saved = next(c for c in json.loads(raw)['observer_contexts'] if c['call_index']==call)
                assert saved == witness['public_context']
                public = saved['public']
                kind = 'older-129-position-selected-by-archived-130-mechanism-check-outside-131-cohort'
            assert set(public) == set(snapshots['129']['original'])
            assert public['exit_placed'] and (public['raincoats'],public['ropes']) == (3,2)
            canonical = (json.dumps(public,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()
            snapshots[str(number)] = dict(original=public,game_seed=seed,decision=call+1,
                source_kind=kind,source_snapshot_sha256=digest(canonical),
                source_packet_sha256=digest(source_packet),source_member=member,source_member_sha256=digest(raw),state_before=dict(departed=False))
        fields = ('study_id','pairs','wins_candidate','wins_control','both_win','neither_win','only_candidate_win','only_control_win',
                  'paired_win_difference','paired_risk_difference_95pct_interval','exact_two_sided_discordant_p',
                  'primary_positive_superiority','policy_sha256','source_head','seeds','action_differing_pairs')
        row = {k:summary[k] for k in fields}
        row.update(number=number,date='2026-11-25',name=name,class_name='JointCleanupPolicy',code_file=policy_file+'.txt',
            source_summary=summary_name,source_summary_sha256=digest(summary_bytes),source_packet_sha256=digest(packet),
            adopted=False,control_number=129,control_policy_sha256=controls[129]['policy_sha256'],
            archived_summary_sha256=digest(archived_summary),
            dependencies_sha256={filename+'.txt':freeze[filename] for filename in dependencies})
        if number == 131:
            row['dependencies_sha256']['canonical-deck-v1.json.txt'] = digest(deck)
        recent['studies'] = [s for s in recent['studies'] if s['number'] != number] + [row]
    recent['studies'].sort(key=lambda s:s['number'])
    recent['as_of'] = '2026-11-30'
    recent_path.write_text(json.dumps(recent,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    snapshots_path.write_text(json.dumps(snapshots,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    notes = []
    for number,filename in [(130,'local130-result-20261106.json'),(132,'local132-archived-ranking-result-20261125.json'),(134,'local134-archived-feasibility-result-20261125.json')]:
        note = dict(number=number,source_file=filename,source_sha256=digest((PRIVATE/filename).read_bytes()),new_games=0,new_seeds=0)
        if number == 134:
            record = read(filename)
            note['examined_positions'] = sum(c['examined'] for c in record['cohorts'])
            note['baseline_failures'] = {key:sum(c['control_status'].get(key,0) for c in record['cohorts']) for key in ('SINGLE_TARGET_DEAD','PAIR_DEAD')}
        notes.append(note)
    (HERE/'inputs/research-notes.json').write_text(json.dumps(dict(as_of='2026-11-30',notes=notes),indent=2)+'\n',encoding='utf-8')
    print('Imported studies131/133 and archived-only source pins; private packets/operational records excluded.')


if __name__ == '__main__':
    main()
