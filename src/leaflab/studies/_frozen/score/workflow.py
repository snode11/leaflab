"""One finite export → calibration → separate evaluation; no retries/resume."""
import json
from pathlib import Path
import time
import traceback
from . import analysis
from .protocol import NAMES, encoded, pin, digest, require, validate_protocol


def write(path, value):
    with Path(path).open('xb') as stream:
        stream.write(encoded(value))


def inventory(root):
    root = Path(root)
    files = []
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'symlink in outputs')
        if path.is_file():
            raw = path.read_bytes()
            files.append(dict(path=path.relative_to(root).as_posix(), **pin(raw)))
    return files


def run(protocol, scorer, loader, output, *, guard, runtime_info=None):
    validate_protocol(protocol)
    out = Path(output); out.mkdir(parents=True, exist_ok=False); (out/'scores').mkdir()
    write(out/'protocol.json', protocol)
    write(out/'started.json', dict(kind=protocol['kind'], protocol_sha256=digest(protocol),
          native_model_loads=1 if protocol['kind']=='real' else 0, training_updates=0,
          runtime=runtime_info, observed_epoch=time.time()))
    done = 0; started = time.monotonic()
    def progress(stage, name=None):
        value = dict(stage=stage, checkpoint=name, photos_scored=done,
                     candidates_scored=done*3, seconds=time.monotonic()-started, observed_epoch=time.time())
        temp = out/'progress.tmp'; temp.write_bytes(encoded(value)); temp.replace(out/'progress.json')
        print(json.dumps(value, sort_keys=True), flush=True)
    try:
        exports = {part:{} for part in ('calibration','evaluation')}
        for name in NAMES:
            guard(); scorer.restore(name); progress('scoring', name)
            with (out/'scores'/f'{name}.jsonl').open('x') as stream:
                for part in exports:
                    rows = []
                    for item in protocol[part]:
                        guard()
                        image = loader(item)
                        try:
                            result = scorer.score(image)
                        finally:
                            close = getattr(image,'close',None)
                            if close is not None: close()
                        row = dict(image_id=item['image_id'], partition=part, **result)
                        rows.append(row); stream.write(json.dumps(row,allow_nan=False,sort_keys=True)+'\n'); stream.flush()
                        done += 1
                        if done % 20 == 0: progress('scoring',name)
                    exports[part][name] = rows
            progress('checkpoint_scored',name)
        for part, values in exports.items():
            analysis.validate_scores(protocol,values,part)
            write(out/f'{part}-scores.json', values)
        guard(); progress('calibrating')
        # Only calibration scores/truths enter the finite fit.
        fitted = analysis.fit_all(protocol,exports['calibration']); write(out/'offsets.json',fitted)
        guard(); comparison = analysis.evaluate(protocol,exports['evaluation'],fitted)
        write(out/'comparison.json',comparison)
        require(done*3 == protocol['candidate_sequences'], 'finite work count differs')
        progress('completed')
        completed = dict(schema='leaflab_score_adjustment_completed_v1', kind=protocol['kind'],
             held_test=False, checkpoint_names=list(NAMES), photos_scored=done,
             candidate_sequences=done*3, training_updates=0, protocol_sha256=digest(protocol),
             comparison_sha256=digest(comparison), seconds=time.monotonic()-started)
        write(out/'completed.json',completed)
        write(out/'inventory.json',dict(kind=protocol['kind'],files=inventory(out)))
        verify_output(out)
        return completed
    except BaseException as exc:
        progress('failed')
        write(out/'failed.json',dict(error_type=type(exc).__name__,error=str(exc),
              traceback=traceback.format_exc(),automatic_retry=False,photos_scored=done))
        raise


def verify_output(root):
    root = Path(root)
    require(root.is_dir() and not (root/'failed.json').exists() and (root/'inventory.json').is_file(),
            'incomplete or failed output')
    read = lambda name: json.loads((root/name).read_bytes())
    record = read('inventory.json'); actual = [r for r in inventory(root) if r['path'] != 'inventory.json']
    require(record['files'] == actual, 'output inventory readback differs')
    expected = {'protocol.json','started.json','progress.json','completed.json','comparison.json','offsets.json',
                'calibration-scores.json','evaluation-scores.json',*(f'scores/{n}.jsonl' for n in NAMES)}
    require({r['path'] for r in actual} == expected, 'unexpected/missing output files')
    protocol = read('protocol.json'); validate_protocol(protocol)
    cal, ev = (read(f'{part}-scores.json') for part in ('calibration','evaluation'))
    for name in NAMES:
        raw = [json.loads(line) for line in (root/f'scores/{name}.jsonl').read_text().splitlines()]
        require(raw == cal[name]+ev[name], 'raw score/export binding differs')
    fitted = analysis.fit_all(protocol,cal); require(fitted == read('offsets.json'), 'calibration recomputation differs')
    comparison = analysis.evaluate(protocol,ev,fitted)
    require(comparison == read('comparison.json'), 'evaluation recomputation differs')
    completed = read('completed.json')
    require(completed['schema']=='leaflab_score_adjustment_completed_v1' and completed['kind']==protocol['kind']
            and completed['held_test'] is False and completed['training_updates']==0
            and completed['checkpoint_names']==list(NAMES) and completed['protocol_sha256']==digest(protocol)
            and completed['candidate_sequences']==protocol['candidate_sequences']
            and completed['photos_scored']*3==protocol['candidate_sequences']
            and completed['comparison_sha256']==digest(comparison), 'completion binding differs')
    return dict(kind=protocol['kind'],files=len(actual),raw_bytes=sum(r['bytes'] for r in actual),
                every_file_readback='pass',metrics_recomputed='pass',held_test=False,training_updates=0)
