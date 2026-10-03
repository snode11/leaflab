"""Stream and authenticate a selected six-fit backup, without extraction/models."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import stat
import tarfile

from experiments.leaf_refinement.assets import (digest, json_bytes, local_path, read_bytes,
    valid_sha, write_new, SOURCE_REVISION, ENCODER_SHA256, ENCODER_BYTES)
from experiments.leaf_refinement.evaluate import prepare_incumbent
from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
from experiments.leaf_adaptation.admission import MEMBERS
from experiments.leaf_adaptation.protocol import (BASE_SEED, FIELDS, LABELS, RECIPE,
    validate_authority, validate_prediction_rows)

HEADROOM_BYTES = 15 * 2**30
CHUNK_BYTES = 2**20
JOBS = tuple((fold, arm) for fold in range(3) for arm in ('B', 'R'))
TRAINER_NAMES = {
    'experiments/'+name for name in (
        'leaf_adaptation/__init__.py', 'leaf_adaptation/model.py', 'leaf_adaptation/train.py',
        'leaf_adaptation/protocol.py', 'leaf_refinement/__init__.py', 'leaf_refinement/assets.py',
        'leaf_refinement/model.py', 'leaf_refinement/runtime.py', 'leaf_refinement/train.py',
        'leaf_refinement/evaluate.py')}
PRODUCER_NAMES = TRAINER_NAMES | {
    f'experiments/leaf_adaptation/{name}.py' for name in ('admission', 'campaign', 'runner', 'export', 'evaluate')}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def _json(raw):
    return json.loads(raw, object_pairs_hook=_unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def _name(name):
    _require(type(name) is str and name and not name.startswith('/') and '\\' not in name
        and all(part not in ('', '.', '..') for part in name.split('/'))
        and all(ord(c) >= 32 and ord(c) != 127 for c in name), 'unsafe archive member')


def check_incoming_space(destination, incoming_bytes):
    """Run BEFORE a caller transfers anything; this helper never copies files."""
    destination = local_path(destination)
    _require(destination.is_dir(), 'existing backup destination directory required')
    _require(type(incoming_bytes) is int and incoming_bytes >= 0, 'exact nonnegative incoming byte count required')
    free = shutil.disk_usage(destination).free
    _require(free-incoming_bytes >= HEADROOM_BYTES, 'backup must retain at least 15 GiB free')
    return dict(free_bytes=free, incoming_bytes=incoming_bytes,
                headroom_after_bytes=free-incoming_bytes, required_headroom_bytes=HEADROOM_BYTES)


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _stream_archive(path, expected, names):
    """One held descriptor, bounded chunks; checkpoints never enter metadata RAM."""
    metadata, hashes, sizes = {}, {}, {}
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        _require(stat.S_ISREG(before.st_mode), 'regular archive required')
        outer = hashlib.sha256()
        while block := stream.read(CHUNK_BYTES):
            outer.update(block)
        _require(outer.hexdigest() == expected, 'archive checksum conflict')
        stream.seek(0)
        metadata_size = 0
        with tarfile.open(fileobj=stream, mode='r|gz') as archive:
            for member in archive:
                _name(member.name)
                _require(member.isfile() and not member.issparse() and not member.pax_headers,
                         'only ordinary regular archive members permitted')
                _require(member.name in names and member.name not in hashes, 'unknown or duplicate member')
                checkpoint = member.name.endswith('/adapted.pt')
                _require(0 <= member.size <= (512*2**20 if checkpoint else 16*2**20), 'member size limit')
                hasher, chunks, count = hashlib.sha256(), [], 0
                source = archive.extractfile(member)  # Opens a member stream; never extracts to disk.
                while block := source.read(CHUNK_BYTES):
                    hasher.update(block)
                    count += len(block)
                    if not checkpoint:
                        metadata_size += len(block)
                        _require(metadata_size <= 64*2**20, 'metadata memory limit')
                        chunks.append(block)
                _require(count == member.size, 'truncated member')
                hashes[member.name], sizes[member.name] = hasher.hexdigest(), count
                if not checkpoint:
                    metadata[member.name] = b''.join(chunks)
        _require(set(hashes) == names, 'missing selected member')
        _require(_identity(before) == _identity(os.fstat(stream.fileno()))
                 == _identity(path.stat(follow_symlinks=False)), 'archive changed during verification')
    return metadata, hashes, sizes, before.st_size


def _provenance(data, hashes, complete):
    """In-memory counterpart of accepted campaign.validate_preserved relationships."""
    config, producers = _json(data['inputs/config.json']), _json(data['inputs/producers.json'])
    _require(hashes['inputs/config.json'] == complete['config_sha256'], 'config pin conflict')
    from experiments.leaf_adaptation.runner import validate_config
    validate_config(config, now=config['resource']['started_at'])  # Historical clock, not a new execution gate.
    _require(config['execution_authorized'] is True, 'completed execution must have configured authority')
    _require(type(producers) is dict and set(producers) == PRODUCER_NAMES
             and digest(producers) == config['producer_sha256'], 'closed producer map conflict')
    inventory = _json(data['inputs/retained/incumbent_inventory.json'])
    _require(type(inventory) is dict and set(inventory) == set(MEMBERS), 'retained inventory members')
    expected = {'inputs/config.json': complete['config_sha256'],
        'inputs/admission.json': config['admission_sha256'],
        'inputs/producers.json': hashlib.sha256(json_bytes(producers)+b'\n').hexdigest(),
        'inputs/retained/incumbent_inventory.json': config['inventory_sha256']}
    expected.update({'inputs/retained/'+name: sha for name, sha in inventory.items()})
    expected.update({'producer/'+name: sha for name, sha in producers.items()})
    for name, sha in expected.items():
        _require(valid_sha(sha) and hashes[name] == sha, 'original provenance pin conflict')
    retained = {name:data['inputs/retained/'+name] for name in MEMBERS}
    prepared = prepare_incumbent(retained, expected_member_hashes=inventory)
    validate_authority(prepared['authority'])
    expected['inputs/prepared.json'] = hashlib.sha256(json_bytes(prepared)+b'\n').hexdigest()
    campaign = dict(config_sha256=complete['config_sha256'], authority_sha256=digest(prepared['authority']),
        producer_sha256=config['producer_sha256'], engineering=prepared['authority']['synthetic'],
        resource=config['resource'], automatic_promotion=False)
    expected['campaign.json'] = hashlib.sha256(json_bytes(campaign)+b'\n').hexdigest()
    expected['inputs/environment.json'] = hashes['inputs/environment.json']
    _require(expected == complete['provenance_sha256s']
             and all(hashes[name] == sha for name, sha in expected.items()), 'preserved provenance relationship conflict')
    environment = _json(data['inputs/environment.json'])
    _require(type(environment) is dict and all(type(environment.get(k)) is str and environment[k]
        for k in ('python', 'implementation', 'platform')) and type(environment.get('packages')) is dict
        and environment.get('hardware_feasibility_measured') is False, 'captured environment schema')
    admission = _json(data['inputs/admission.json'])
    _require(type(admission) is dict and type(admission.get('schema_version')) is int
        and admission['schema_version'] == 1 and admission.get('architecture') == 'dinov2_vits14'
        and admission.get('source_revision') == SOURCE_REVISION and admission.get('weights_sha256') == ENCODER_SHA256
        and type(admission.get('weights_bytes')) is int and admission['weights_bytes'] == ENCODER_BYTES
        and admission.get('license') == 'Apache-2.0' and type(admission.get('source_files')) is dict,
        'base encoder admission conflict')
    encoder = {k:admission[k] for k in ('schema_version', 'architecture', 'source_revision',
        'source_files', 'weights_sha256', 'weights_bytes', 'license')}
    encoder['implementation'] = 'author_vit_small_cpu_sdpa_v1'
    _require(complete['engineering'] is prepared['authority']['synthetic'], 'engineering authority conflict')
    return prepared, config, producers, encoder


def _fits(data, hashes, sizes, prepared, config, producers, encoder):
    """Accepted terminal receipt equations, evaluated against streamed byte pins."""
    authority = prepared['authority']
    streams, receipts = {'B':[], 'R':[]}, {}
    for fold, arm in JOBS:
        prefix = f'jobs/fold-{fold}-{arm}/'
        receipt = _json(data[prefix+'receipt.json'])
        _require(type(receipt) is dict, 'fit receipt object required')
        fit = sorted((r for r in authority['records'] if r['fold'] != fold), key=lambda r:r['image_id'])
        held = sorted((r for r in authority['records'] if r['fold'] == fold), key=lambda r:r['image_id'])
        expected = dict(schema_version=1, method='leaf_dino_adaptation_v1', arm=arm, fold=fold,
            base_seed=BASE_SEED, actual_seed=BASE_SEED+fold, epochs=50, optimizer_steps=50*math.ceil(len(fit)/12),
            labels=list(LABELS), engineering=authority['synthetic'], recipe=RECIPE,
            authority_sha256=digest(authority), fit_image_ids=[r['image_id'] for r in fit],
            held_image_ids=[r['image_id'] for r in held],
            fit_items_sha256=digest([{k:r[k] for k in FIELDS} for r in fit]),
            held_items_sha256=digest([{k:r[k] for k in FIELDS} for r in held]),
            encoder_identity=encoder, admission_sha256=config['admission_sha256'],
            preprocess_identity=PREPROCESS_IDENTITY, producer_sha256={k:producers[k] for k in TRAINER_NAMES},
            device=config['device'], complete=True,
            outputs={name:hashes[prefix+name] for name in ('adapted.pt','held_predictions.jsonl')},
            adapted_bytes=sizes[prefix+'adapted.pt'])
        _require(all(json_bytes(receipt.get(k)) == json_bytes(v) for k,v in expected.items()), 'fit receipt identity conflict')
        for key in ('initialization_sha256','batch_schedule_sha256','anchor_sha256','frozen_prefix_sha256'):
            _require(valid_sha(receipt.get(key)), 'training identity required')
        names, losses = receipt.get('trainable_encoder_names'), receipt.get('training_losses')
        _require(type(names) is list and names and all(type(n) is str and n.startswith(
            ('blocks.8.','blocks.9.','blocks.10.','blocks.11.','norm.')) for n in names)
            and len(names) == len(set(names)), 'trainable names conflict')
        _require(type(losses) is list and len(losses) == 50 and all(type(x) in (int,float)
            and math.isfinite(x) and x >= 0 for x in losses), 'terminal training history required')
        rows = [_json(line) for line in data[prefix+'held_predictions.jsonl'].splitlines()]
        validate_prediction_rows(rows, authority, fold=fold)
        streams[arm].extend(rows)
        receipts[(fold,arm)] = receipt
        if arm == 'R':
            _require(all(receipt[k] == receipts[(fold,'B')][k] for k in ('initialization_sha256',
                'batch_schedule_sha256','anchor_sha256','frozen_prefix_sha256','trainable_encoder_names')),
                'paired initialization or sampling conflict')
    from experiments.leaf_adaptation.evaluate import evaluate
    expected_evaluation = evaluate(authority, streams, incumbent=prepared['incumbent']['rows'])
    _require(json_bytes(_json(data['evaluation.json'])) == json_bytes(expected_evaluation), 'evaluation relationship conflict')


def verify_backup(archive, receipt, completion, *, expected_sha256):
    """Verify already received files. Trusted expected SHA must come separately."""
    try:
        archive, receipt, completion = map(local_path, (archive, receipt, completion))
        _require(type(expected_sha256) is str and valid_sha(expected_sha256), 'trusted archive SHA required')
        receipt_raw, completion_raw = read_bytes(receipt, maximum=2**20), read_bytes(completion, maximum=2**20)
        exported, complete = _json(receipt_raw), _json(completion_raw)
        _require(type(exported) is dict and set(exported) == {'path','sha256','members'}
            and type(exported['path']) is str and exported['sha256'] == expected_sha256, 'export receipt conflict')
        _require(type(complete) is dict and set(complete) == {'schema_version','complete','engineering',
            'automatic_promotion','config_sha256','provenance_sha256s','outputs'}
            and type(complete['schema_version']) is int and complete['schema_version'] == 1
            and complete['complete'] is True and complete['automatic_promotion'] is False
            and type(complete['engineering']) is bool and valid_sha(complete['config_sha256']), 'completion schema conflict')
        outputs = complete['outputs']
        expected = {'campaign.json','evaluation.json','inputs/prepared.json','inputs/config.json',
            'inputs/admission.json','inputs/producers.json','inputs/environment.json'}
        expected.update(f'jobs/fold-{fold}-{arm}/{name}' for fold,arm in JOBS
                        for name in ('adapted.pt','held_predictions.jsonl','receipt.json'))
        expected.update('producer/'+name for name in PRODUCER_NAMES)
        expected.update('inputs/retained/'+name for name in ('incumbent_inventory.json',*MEMBERS))
        _require(type(outputs) is dict and set(outputs) == expected and all(valid_sha(s) for s in outputs.values()),
                 'closed selected members conflict')
        names = expected | {'complete.json'}
        _require(type(exported['members']) is list and exported['members'] == sorted(names), 'export membership conflict')
        data, hashes, sizes, archive_bytes = _stream_archive(archive, expected_sha256, names)
        _require(data['complete.json'] == completion_raw, 'adjacent completion differs from archived completion')
        _require(all(hashes[name] == sha for name,sha in outputs.items()), 'member checksum conflict')
        prepared, config, producers, encoder = _provenance(data, hashes, complete)
        _fits(data, hashes, sizes, prepared, config, producers, encoder)
        return dict(schema_version=1, verified=True, archive_sha256=expected_sha256, archive_bytes=archive_bytes,
            receipt_sha256=hashlib.sha256(receipt_raw).hexdigest(), completion_sha256=hashlib.sha256(completion_raw).hexdigest(),
            checkpoints=6, held_streams=6, engineering=complete['engineering'], automatic_promotion=False,
            full_extraction=False, models_loaded=False, member_sha256=hashes, member_bytes=sizes,
            verification_scope='Trusted outer SHA, exact streamed regular members, reconstructed provenance, six paired fit receipts/rows and source evaluation; no tensor deserialization or training replay.')
    except (OSError, RuntimeError, tarfile.TarError, EOFError, KeyError, TypeError, AttributeError,
            UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('backup unavailable, malformed or inconsistent') from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    space = commands.add_parser('space')
    space.add_argument('--destination', type=Path, required=True)
    space.add_argument('--incoming-bytes', type=int, required=True)
    verify = commands.add_parser('verify')
    for name in ('archive','receipt','completion','output'):
        verify.add_argument('--'+name, type=Path, required=True)
    verify.add_argument('--expected-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'space':
            result = check_incoming_space(args.destination, args.incoming_bytes)
        else:
            output = local_path(args.output)
            _require(not output.exists(), 'fresh verification output required')
            space_result = check_incoming_space(output.parent, 0)  # Archive is already received.
            result = verify_backup(args.archive,args.receipt,args.completion,expected_sha256=args.expected_sha256)
            result['space_at_verification'] = space_result
            raw = json_bytes(result)+b'\n'
            check_incoming_space(output.parent, len(raw))  # Preserve headroom after the new record too.
            write_new(output,raw)
        print(json.dumps(result,sort_keys=True,allow_nan=False))
        return 0
    except (ValueError, OSError) as exc:
        print('Backup verification refused: '+str(exc))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
