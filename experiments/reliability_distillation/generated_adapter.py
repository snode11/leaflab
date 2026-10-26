"""Generated-only connected example. Help imports only the standard library."""
import argparse
from pathlib import Path


def generated_fixture():
    """Textual authority plus fake captures; source_relative_path is never opened."""
    import hashlib
    import numpy as np
    from dataclasses import replace
    from leaflab.reliability import native_contracts as n
    from . import specialist as s
    from .census import census, census_id_for

    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()

    def row(sample, category, role, label):
        return dict(sample_id=sample, source_relative_path=f'generated/{sample}.png',
                    content_sha256=digest(sample), official_split='train' if role in (
                        'bank', 'score_reference') else 'test', category=category, label=label,
                    original_group_ids=[], component_id=sample, alias_ids=[], role=role)

    categories = ('pcb1', 'pcb2', 'candle')
    rows = []
    for category in categories:
        rows.append(row(f'{category}-bank', category, 'bank', 0))
        rows.extend(row(f'{category}-ref-{i:03}', category, 'score_reference', 0) for i in range(100))
    rows.extend(row(f'fit-{i:03}', categories[i % 2], 'fit', 1) for i in range(50))
    rows.extend(row(f'tune-{i:03}', 'candle', 'tune', 1) for i in range(20))
    rows.extend(row(f'correct-{i:03}', category, 'fit', 0) for i, category in enumerate(categories))
    document = dict(schema_version=1, source_id='generated-not-assets', source_revision='a' * 40,
                    source_csv_sha256=digest('generated-csv'), licence_record_id='generated-not-rights',
                    admission_record_id='generated-not-admitted', grouping_version='known-links-v1',
                    allocation_version='generated-v1', allocation_seed=17,
                    rows=sorted(rows, key=lambda r: r['sample_id']))
    document['manifest_id'] = n.canonical_digest(document)
    manifest = n.validate_role_manifest(document)
    specs, profiles, scores, backends = [], {}, [], {}
    calls = []

    class FakeBackend:
        def capture(self, rgb_frame, *, prepared_frame, preprocessing):
            if type(rgb_frame) is not s.GeneratedRGBIntent:
                raise ValueError('not generated')
            assert preprocessing.normalization_passes == 1
            calls.extend(('normalize-once', 'embed-once', 'score-once'))
            descriptors = np.broadcast_to(np.arange(784., dtype=np.float64)[:, None], (784, 1024))
            return s.Capture(descriptors, (28, 28), np.zeros(784), 0.)

    def factory(**kwargs):
        assert kwargs['weights'] is None and kwargs['strict'] and kwargs['local_only']
        assert kwargs['eval'] and kwargs['no_grad']
        return FakeBackend()

    for category in categories:
        spec = n.make_profile_spec(manifest, category=category, checkpoint_record_id='generated-state',
                                   checkpoint_sha256=digest('generated-state-token'))
        normal = tuple(n.NormalScoreRow(r.component_id, r.sample_id, spec.profile_id, spec.bank_id,
                                        spec.specialist_id, spec.preprocessing_id, spec.backend_id, float(i))
                       for i, r in enumerate(spec.score_representatives))
        specs.append(spec)
        scores.extend(normal)
        profiles[spec.profile_id] = n.compile_profile(spec, normal, manifest)
        backends[spec.profile_id] = s.load_generated_backend(spec, s.GeneratedLocalState(
            'generated-state', b'generated-state-token', spec.checkpoint_sha256), factory=factory)
    specs = tuple(specs)
    cid = census_id_for(manifest, specs)
    observations, attempts, banks = {}, [], {}
    for r in manifest.rows:
        if r.role not in ('bank', 'fit', 'tune'):
            continue
        spec = next(spec for spec in specs if spec.category == r.category)
        profile = profiles[spec.profile_id]
        frame = s.prepared_frame_metadata(r, 301, 199, decoder_version='generated-no-decoder')
        fid = n.canonical_digest(n.to_document(frame))
        rgb = s.GeneratedRGBIntent(fid, (224, 224, 3), 'generated-not-pixels')
        capture = s.capture_once(backends[spec.profile_id], rgb, prepared_frame=frame,
                                 preprocessing=s.PreprocessingIntent(spec.preprocessing_id, fid))
        env = s.adapt_capture(r, profile, frame, capture, manifest=manifest, spec=spec)
        oid = n.observation_id(env)
        observations[oid] = env
        if r.role == 'bank':
            banks.setdefault(spec.profile_id, []).append(env)
        else:
            attempts.append(n.TerminalAttempt(1, cid, r.sample_id, r.component_id, r.category, r.role,
                                              manifest.manifest_id, spec.profile_id, spec.specialist_id,
                                              spec.bank_id, spec.preprocessing_id, spec.backend_id,
                                              'ok', None, oid, env.output.raw_score, env.output.decision,
                                              r.label, int(env.output.decision != r.label)))
    retrievals = []
    for attempt in attempts:
        spec = next(spec for spec in specs if spec.profile_id == attempt.profile_id)
        catalog = s.validate_bank_catalog(dict(manifest_id=manifest.manifest_id, profile_id=spec.profile_id,
                                              entries=[n.to_document(e) for e in banks[spec.profile_id]]),
                                          manifest=manifest, spec=spec, profile=profiles[spec.profile_id])
        query = next(r for r in manifest.rows if r.sample_id == attempt.sample_id)
        selection = s.retrieve_normal(query, observations[attempt.observation_id], catalog,
                                       manifest=manifest, spec=spec, profile=profiles[spec.profile_id])
        retrievals.append(dict(query_id=query.sample_id, reference_id=selection.sample_id,
                               observation_id=selection.observation_id, distance=selection.distance,
                               convention='global-descriptor-l2', status=selection.status))
    complete = census(manifest, specs, tuple(attempts), profiles=profiles, observations=observations, census_id=cid)
    # Fail a correct row: observed minima remain, but technical completeness fails.
    partial_attempts = tuple(replace(a, status='failed', failure_code='backend', observation_id=None,
                                     raw_score=None, decision=None, error=None) if a.sample_id == 'correct-000'
                             else a for a in attempts)
    partial = census(manifest, specs, partial_attempts, profiles=profiles, observations=observations, census_id=cid)
    return {'manifest.json': n.to_document(manifest), 'profiles.json': [n.to_document(s) for s in specs],
            'normal_scores.json': [n.to_document(s) for s in scores],
            'observations.json': {k: n.to_document(v) for k, v in sorted(observations.items())},
            'terminals.json': [n.to_document(a) for a in attempts],
            'partial_terminals.json': [n.to_document(a) for a in partial_attempts],
            'retrievals.json': retrievals, 'census.json': complete.to_dict(),
            'partial_census.json': partial.to_dict(),
            'capture_intent.json': {'generated': True, 'captures': len(calls) // 3,
                                    'normalize_calls': calls.count('normalize-once'),
                                    'embed_calls': calls.count('embed-once'), 'score_calls': calls.count('score-once'),
                                    'real_pixel_operations': 0, 'real_native_operations': 0}}


def main(argv=None):
    parser = argparse.ArgumentParser(description='GENERATED ONLY — NO NATIVE CENSUS')
    parser.add_argument('--output', type=Path, required=True, help='new absolute generated output directory')
    args = parser.parse_args(argv)
    # Deterministic preflight precedes fixture work or output mutation.
    if not args.output.is_absolute() or args.output.exists() or args.output.is_symlink():
        print('Generated output requires a new absolute directory')
        return 2
    from leaflab.reliability.contracts import ReliabilityError
    from leaflab.reliability.runtime import write_json
    from leaflab.reliability.native_contracts import canonical_digest
    import hashlib
    try:
        documents = generated_fixture()
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        hashes = {}
        for name, document in sorted(documents.items()):
            write_json(args.output / name, document)
            hashes[name] = hashlib.sha256((args.output / name).read_bytes()).hexdigest()
        receipt = dict(generated=True, native_execution=False, native_gate='not_run',
                       production_admitted=False, output_sha256s=hashes,
                       fixture_id=canonical_digest(documents['manifest.json']))
        write_json(args.output / 'receipt.json', receipt)
    except (OSError, ReliabilityError):
        print('Generated adapter refused or publication incomplete; preserve output')
        return 2
    print('GENERATED ONLY — NO NATIVE CENSUS; native gate NOT RUN')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
