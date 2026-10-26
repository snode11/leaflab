"""Generated metadata and spawnable boundaries; no real assets or ML imports."""
import hashlib
import json


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def overlay_documents():
    records, components, cross, joins = [], {}, [], []
    def add(identity, component, scope, quarantined=True):
        records.append(dict(image_id=identity, component_id=component,
                            role='supported-development-candidate' if scope == 'S' else 'unsupported-nonleaf-candidate',
                            status='quarantined' if quarantined else 'admitted-for-proposed-development',
                            held_fold=0 if scope == 'S' else None))
        item = components.setdefault(component, dict(component_id=component,
            all_known_member_ids=[], supported_ids=[], unsupported_ids=[], held_folds=[0],
            fold_conflict=False, closure_complete=False, original_groups=['original:'+component]))
        item['all_known_member_ids'].append(identity)
        item['supported_ids' if scope == 'S' else 'unsupported_ids'].append(identity)
    for i in range(154):
        add(f'generated:s{i:03}', f'generated:g{i if i < 142 else i-142:03}', 'S')
    for i in range(76):
        add(f'generated:u{i:03}', f'generated:g{140+i if i < 75 else 140:03}', 'U')
    for component, value in sorted(components.items()):
        ancestor='generated:unscored:'+component
        value['all_known_member_ids'].append(ancestor)
        value['outside_parent_member_ids']=[ancestor]
        value['datasets']=['source-a','ancestral-source']
        cross.append(dict(emitted_component_id=component,
            parent_roles={'S': value['supported_ids'][:], 'U': value['unsupported_ids'][:]},
            heldfolds=[0], proposed_scored_sources=['source-a'], known_cross_edges=[dict(
                left=value['all_known_member_ids'][0],right=ancestor,kind='recorded-edge')],
            original_disposition='quarantined'))
    for i in range(44):
        identity, component = f'generated:leaf{i:03}', f'generated:leafg{i:03}'
        add(identity, component, 'S')
        joins.append(dict(image_id=identity, emitted_component_id=component,
                          exact_leaf_id=None, held_fold=0,known_held_fold_conflict=False))
    selectors = dict(preserve_original_files=True,
        composition='Use historical admission and producer bindings together with this ruling and the exact ledger selectors. This is not an overwrite of earlier quarantine or an app policy.',
        source_spanning_selector=dict(file='outputs/selective_prediction/preparation_20261008/resolution_ledger.json',
        array='cross_source_components',predicate='emitted_component_id is not null',
        component_id_field='emitted_component_id',image_id_fields=['parent_roles.S','parent_roles.U'],
        expected_components=215,expected_S_ids=154,expected_U_ids=76,
        new_disposition='eligible-for-proposed-conditional-development',
        override_reason_only='Historical source-spanning ancestry refusal; scored-member source is unique and all ancestral links remain intact.'),
        exact_leaf_gap_selector=dict(file='outputs/selective_prediction/preparation_20261008/resolution_ledger.json',
        array='plantvillage_leaf_joins',image_id_field='image_id',component_id_field='emitted_component_id',
        expected_unique_ids=44,new_disposition='eligible-for-proposed-conditional-development',
        override_reason_only='Historical positive exact-leaf-join requirement, not any actual unresolved known edge. Historical closure_complete=false stays unchanged and is not a biological-independence certificate.'),
        expected_distinct_overridden_ids=274,all_other_dispositions_unchanged=True,
        unknown_or_new_conflicts='Refuse rather than broaden an exact selector, weaken a group, silently drop a member or infer this ruling covers a new conflict.')
    return dict(admission=dict(records=records, known_components=list(components.values())),
        bindings=dict(known_component_bindings=[dict(component_id=x, held_folds=[0], fold_conflict=False)
                                               for x in components]),
        ledger=dict(cross_source_components=cross, plantvillage_leaf_joins=joins),
        adjudication=dict(sparse_eligibility_overlay=selectors))


def generated_components(count=75):
    return tuple(dict(component_id=f'generated:g{i:03}', unsupported_ids=[f'generated:u{i:03}'],
                      held_folds=[i % 3] if i < 2 else []) for i in range(count))


def panel_and_scores(supported=4, unsupported=1, *, mixed=False):
    from leaflab.selective.validation_inputs import PanelRow, DeclaredPanel, ScoreRow, panel_inputs
    from leaflab.inference.contracts import canonical
    rows, scores, held = [], [], []
    for i in range(supported+unsupported):
        scope = 'S' if i < supported else 'U'
        identity = f'generated:{"s" if scope == "S" else "u"}{i:03}'
        label = ('early_blight', 'late_blight', 'leaf_mold')[i % 3]
        item = dict(image_id=identity, dataset_id='generated-source', group_id=f'old:{i}',
                    image_sha256=digest(identity), label_id=label, split='train', image_path=f'{i}.jpg')
        component = 'generated:mixed' if mixed and i in (0, supported) else f'generated:g{i:03}'
        fold = 0 if component == 'generated:mixed' else i % 3
        rows.append(PanelRow(identity, 'generated-source', component, item['group_id'], scope,
            label if scope == 'S' else None, 'generated-reference', fold,
            item['image_sha256'], item['image_path'], canonical(item)))
        p = [.1, .1, .1]; p[i % 3] = .8
        if i == 1:
            p = [.8, .1, .1]
        prediction = dict(item, labels=['early_blight','late_blight','leaf_mold'], probabilities=p,
            predicted_label=('early_blight','late_blight','leaf_mold')[p.index(max(p))], fold=fold,
            arm='cross_source', synthetic=False)
        if scope == 'S':
            held.append(prediction)
        scores.append(ScoreRow(identity, 'success', 'success',
            tuple([.7-i*.01]*3+[.1]*7), tuple(p), prediction['predicted_label'],
            canonical({'generated':'clip'}), canonical({'generated':'compact','fold':fold})))
    inputs = panel_inputs(tuple(rows), held_rows=tuple(held), generated=True)
    from dataclasses import replace
    from leaflab.selective.validation_inputs import cached_identity
    panel=DeclaredPanel(tuple(rows),canonical(inputs),True)
    scores=tuple(replace(s,specialist_identity_json=cached_identity(panel,r))
                 if r.scope=='S' else s for r,s in zip(rows,scores))
    return panel,scores


class GeneratedScope:
    def __init__(self, spec):
        self.spec = spec
    def __enter__(self):
        import sys
        import socket
        def forbidden(*args,**kwargs):
            raise AssertionError('generated worker network access')
        socket.create_connection=forbidden
        assert not any(name.split('.')[0] in ('torch','torchvision','open_clip','PIL','numpy') for name in sys.modules)
        self.check_reservation('scope_load')
        return self
    def __exit__(self, *args):
        pass
    def identity(self):
        return {'generated':'clip'}
    def check_reservation(self,kind):
        from pathlib import Path
        events=json.loads((Path(self.spec['journal_root'])/'runtime.json').read_bytes())['events']
        assert any(e['kind']==kind and e['status']=='reserved' for e in events)
    def encode_text(self, text):
        self.check_reservation('scope_text')
        import math
        x = .7 if 'with early blight' in text or 'with late blight' in text or 'with leaf mold' in text else .1
        return [x, math.sqrt(1-x*x)]+[0.]*510
    def encode_image(self, data):
        self.check_reservation('scope_image')
        return [1.]+[0.]*511


class GeneratedFold:
    def __init__(self, spec):
        self.spec = spec
    def __enter__(self):
        import sys
        import socket
        def forbidden(*args,**kwargs):
            raise AssertionError('generated worker network access')
        socket.create_connection=forbidden
        assert not any(name.split('.')[0] in ('torch','torchvision','open_clip','PIL','numpy') for name in sys.modules)
        from pathlib import Path
        events=json.loads((Path(self.spec['journal_root'])/'runtime.json').read_bytes())['events']
        assert any(e['kind']=='fold_load' and e['status']=='reserved' for e in events)
        return self
    def __exit__(self, *args):
        pass
    def predict(self, record, *, deadline):
        from pathlib import Path
        events=json.loads((Path(self.spec['journal_root'])/'runtime.json').read_bytes())['events']
        assert any(e['kind']=='specialist' and e['status']=='reserved' for e in events)
        return {'probabilities':[.8,.1,.1], 'predicted_label':'early_blight',
                'identity':{'generated':'compact','fold':self.spec['fold']}}


class SlowScope(GeneratedScope):
    def encode_image(self, data):
        import time
        time.sleep(3)
        return super().encode_image(data)


class MalformedScope(GeneratedScope):
    def encode_image(self,data):
        return [0.]


class BadCloseScope(GeneratedScope):
    def __exit__(self,*args):
        raise RuntimeError('private third-party detail')


class WrongFold(GeneratedFold):
    def predict(self,record,*,deadline):
        return dict(super().predict(record,deadline=deadline),identity={'generated':'compact','fold':99})


def fake_image(row):
    return row.sample_id.encode()


def healthy_monitor(pid):
    return dict(rss_bytes=1024, free_bytes=20*2**30, output_bytes=0)


def full_documents():
    from leaflab.inference.contracts import LABELS
    docs = overlay_documents()
    records = docs['admission']['records']
    components = {x['component_id']:x for x in docs['admission']['known_components']}
    for i in range(382):
        identity = f'generated:extra{i:03}'
        fold = 1 if i < 192 else 2
        group = i % 134 if fold == 1 else 134+(i-192) % 132
        component = f'generated:extrag{group:03}'
        records.append(dict(image_id=identity,component_id=component,held_fold=fold,
            role='supported-development-candidate',status='admitted-for-proposed-development'))
        c = components.setdefault(component,dict(component_id=component,all_known_member_ids=[],
            supported_ids=[],unsupported_ids=[],held_folds=[fold],fold_conflict=False,
            closure_complete=True,original_groups=['old:'+component]))
        c['all_known_member_ids'].append(identity); c['supported_ids'].append(identity)
    docs['admission']['known_components'] = list(components.values())
    docs['bindings']['known_component_bindings'] = [dict(component_id=c['component_id'],
        held_folds=c['held_folds'],fold_conflict=False) for c in components.values()]
    leaf_last = records[154+76+43]
    leaf_last['held_fold'] = 1
    docs['ledger']['plantvillage_leaf_joins'][-1]['held_fold']=1
    components[leaf_last['component_id']]['held_folds'] = [1]
    docs['bindings']['known_component_bindings'] = [dict(component_id=c['component_id'],
        held_folds=c['held_folds'],fold_conflict=False) for c in components.values()]
    items, held = [], []
    for r in records:
        label = LABELS[len(items) % 3]
        item = dict(image_id=r['image_id'],dataset_id='source-a',group_id='old:'+r['component_id'],
            image_sha256=digest(r['image_id']),label_id=label,split='train',image_path=f'{len(items)}.jpg')
        items.append(item)
        if r['role']=='supported-development-candidate':
            held.append(dict(item,labels=list(LABELS),probabilities=[.8,.1,.1],
                predicted_label='early_blight',fold=r['held_fold'],arm='cross_source',synthetic=False))
    docs['inventory'] = {'items':items}
    docs['eligibility'] = dict(excluded_image_ids=[r['image_id'] for r in records
        if r['role']=='unsupported-nonleaf-candidate'],rule='human-confirmed nonleaf exclusion')
    docs['bindings']['folds'] = [dict(fold=i,held_ids=[r['image_id'] for r in held if r['fold']==i],
        labels=list(LABELS),arm='cross_source') for i in range(3)]
    return docs, tuple(held)
