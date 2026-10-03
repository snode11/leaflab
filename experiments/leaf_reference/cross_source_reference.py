"""Selected small-record reuse; never extract weights or load a VLM.

Archive verification is inherited from retained receipts, not replayed here.
Every selected record is reauthenticated against its prediction binding and the
current canonical leaf population. Historical host paths remain provenance only.
"""
from pathlib import Path, PurePosixPath
import tarfile
import tempfile

from .cross_source_campaign_evaluate import admit_campaign, validate_campaign_bundle, _sha
from .evaluate import LABELS, evaluate, write_report
from .investigator_gpu_evaluate import _digest, items_digest
from .student_evaluate import _bytes, _json
from .qwen8_runtime import PROMPT_SHA256, PARSER_VERSION
from .train import _json_bytes

CONDITIONS=('qwen_pretrained','qwen_lora','qwen8b_pretrained','qwen8b_lora')
FILENAMES=dict(source='source.json',target='target.json',predictions='predictions.jsonl',
               binding='predictions.jsonl.binding.json')


def _relative(name):
    if type(name) is not str:
        raise ValueError('relative record name required')
    path=PurePosixPath(name)
    if (not path.parts or path.is_absolute() or '..' in path.parts or path.as_posix()!=name
            or '\\' in name or ':' in path.parts[0] or any(ord(c)<32 for c in name)):
        raise ValueError('safe canonical relative record name required')
    return path


def read_archive_records(archive,members,*,nested_member=None):
    """Stream only explicitly named small JSON/JSONL/Markdown records into RAM."""
    if type(members) not in (list,tuple) or not members or len(set(members))!=len(members):
        raise ValueError('unique selected small records required')
    for name in members:
        if _relative(name).suffix not in ('.json','.jsonl','.md'):
            raise ValueError('only small metadata/prediction records may be selected')
    selected={};seen=set();total=0
    def collect(stream):
        nonlocal total
        for member in stream:
            if member.name not in members:continue
            if member.name in seen or not member.isfile() or not 0<=member.size<=8*1024*1024:
                raise ValueError('unique bounded regular archive record required')
            seen.add(member.name);total+=member.size
            if total>24*1024*1024:raise ValueError('small-record import limit exceeded')
            handle=stream.extractfile(member)
            if handle is None:raise ValueError('record is unreadable')
            raw=handle.read(member.size+1)
            if len(raw)!=member.size:raise ValueError('truncated archive record')
            selected[member.name]=raw
    path=Path(archive).absolute()
    if path.is_symlink() or path.resolve()!=path or not path.is_file():
        raise ValueError('regular archive required')
    with tarfile.open(path,'r|*') as stream:
        if nested_member is None:collect(stream)
        else:
            _relative(nested_member);found=False
            for member in stream:
                if member.name!=nested_member:continue
                if found or not member.isfile():raise ValueError('unique regular nested archive required')
                found=True
                with tarfile.open(fileobj=stream.extractfile(member),mode='r|*') as nested:
                    collect(nested)
            if not found:raise ValueError('nested archive absent')
    if set(selected)!=set(members):raise ValueError('selected record absent')
    return selected


def _authenticate(entry,bundle):
    condition=entry['condition']
    if condition not in CONDITIONS:raise ValueError('unsupported reference condition')
    historical=admit_campaign(entry['source'],entry['target'],synthetic=bundle['synthetic'])
    for key in ('source_items_sha256','target_items_sha256','cohort_sha256','labels'):
        if historical[key]!=bundle[key]:raise ValueError('historical reference cohort differs')
    raw=_bytes(entry['predictions']);binding=_json(_bytes(entry['binding']))
    is8=condition.startswith('qwen8b')
    expected=dict(schema_version=1,synthetic=bundle['synthetic'],condition=condition,
        method_id='qwen8b_leaf_lora_v1' if is8 else 'qwen_leaf_lora_v1',
        model_id='Qwen/Qwen3-VL-8B-Instruct' if is8 else 'Qwen/Qwen3-VL-4B-Instruct',
        model_revision='0c351dd01ed87e9c1b53cbc748cba10e6187ff3b' if is8 else 'ebb281ec70b05090aa6165b016eac8ec08e71b17',
        manifest_sha256=historical['target_manifest_sha256'],source_manifest_sha256=historical['source_manifest_sha256'],
        labels=list(LABELS),parser_version=PARSER_VERSION,prompt_sha256=PROMPT_SHA256,output_sha256=_sha(raw))
    if (type(binding) is not dict or type(binding.get('schema_version')) is not int
            or binding.get('synthetic') is not bundle['synthetic']
            or any(binding.get(k)!=v for k,v in expected.items()) or not _digest(binding.get('snapshot_sha256'))):
        raise ValueError('reference model/cohort/prompt/output receipt mismatch')
    codes=binding.get('code_sha256s')
    if type(codes) is not dict or not codes or any(type(k) is not str or not k or not _digest(v) for k,v in codes.items()):
        raise ValueError('reference producer identities required')
    if ('adapter_sha256' not in binding or
            (condition.endswith('_pretrained') and binding['adapter_sha256'] is not None) or
            (condition.endswith('_lora') and not _digest(binding['adapter_sha256']))):
        raise ValueError('reference adapter condition mismatch')
    if not raw.endswith(b'\n'):raise ValueError('complete reference JSONL required')
    if is8:
        from .qwen8_evaluate import _read_predictions
        if Path(entry['binding'])!=Path(str(entry['predictions'])+'.binding.json'):
            raise ValueError('canonical prediction binding sibling required')
        identity=dict(scope='external',manifest_sha256=historical['target_manifest_sha256'],
            population_items_sha256=bundle['target_items_sha256'],source_cohort_sha256=bundle['cohort_sha256'],
            source_manifest_sha256=historical['source_manifest_sha256'],
            validation_items_sha256=items_digest([r for r in bundle['source_items'] if r['split']=='validation']))
        rows,_,_=_read_predictions(entry['predictions'],dict(items=bundle['items']),identity,bundle['synthetic'])
    else:
        from .qwen_evaluate import _rows
        rows=[_json(line) for line in raw.splitlines()]
        if _rows(bundle['items'],rows)!=(condition,bundle['synthetic']):raise ValueError('reference row condition mismatch')
    if len(rows)!=len(bundle['items']):raise ValueError('reference stream incomplete; not silently filtered')
    return rows,binding


def build_reference_manifest(bundle,candidates,output_dir):
    """Copy admitted small records, record explicit exclusions; no metrics run."""
    validate_campaign_bundle(bundle)
    output=Path(output_dir).absolute()
    if output.exists() or output.is_symlink() or output.resolve()!=output:
        raise ValueError('fresh real reference directory required')
    included=[];excluded=[];contents={};seen=set()
    for entry in candidates:
        condition=entry.get('condition')
        if condition not in CONDITIONS or condition in seen:raise ValueError('unique supported candidate conditions required')
        seen.add(condition)
        if entry.get('exclusion_reason'):
            excluded.append(dict(condition=condition,reason=entry['exclusion_reason']));continue
        try:
            _,binding=_authenticate(entry,bundle)
            raw={key:_bytes(entry[key]) for key in FILENAMES}
        except (ValueError,OSError) as exc:
            excluded.append(dict(condition=condition,reason=str(exc)));continue
        files={key:f'{condition}/{name}' for key,name in FILENAMES.items()}
        contents.update({files[key]:value for key,value in raw.items()})
        included.append(dict(condition=condition,files=files,
            sha256={key:_sha(value) for key,value in raw.items()},
            provenance=entry.get('provenance',{}),model_id=binding['model_id'],model_revision=binding['model_revision']))
    for condition in CONDITIONS:
        if condition not in seen:excluded.append(dict(condition=condition,reason='reference not supplied'))
    for name,raw in sorted(contents.items()):
        path=output/name;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(raw)
    manifest=dict(schema_version=1,method_id='leaf_cross_source_reference_v1',synthetic=bundle['synthetic'],
        source_items_sha256=bundle['source_items_sha256'],target_items_sha256=bundle['target_items_sha256'],
        cohort_sha256=bundle['cohort_sha256'],included=included,excluded=excluded,
        limits='retained single-training-seed VLM references; exposed leaf cohort; not matched compute or three-seed replications; no weights loaded')
    write_report(output/'manifest.json',manifest)
    return output/'manifest.json'


def prepare_local_references(bundle,archive_root,output_dir):
    """Import the two retained leaf-only archives, inheriting prior verification.

    No whole archive checksum replay, no model extraction, no metric publication.
    Exact selected-byte hashes and original producer bindings are rechecked.
    """
    validate_campaign_bundle(bundle)
    root=Path(archive_root);candidates=[]
    with tempfile.TemporaryDirectory(prefix='leaf-reference-records-') as temporary:
        for family in ('4b','8b'):
            conditions=CONDITIONS[:2] if family=='4b' else CONDITIONS[2:]
            folder=root/('leaf_combined_20260922' if family=='4b' else 'full_leaf_refinement_20260923')
            archive=folder/('leaf_matched_results.tar.gz' if family=='4b' else 'full_refinement_results.tar.gz')
            verification=folder/('matched_backup_verification.json' if family=='4b' else 'backup_verification.json')
            try:
                receipt_raw=_bytes(str(archive)+'.json');verified_raw=_bytes(verification)
                receipt=_json(receipt_raw);verified=_json(verified_raw)
                if (verified.get('verified') is not True or not _digest(verified.get('sha256'))
                        or verified['sha256']!=receipt.get('sha256') or verified.get('bytes')!=receipt.get('bytes')
                        or archive.stat().st_size!=verified['bytes']):
                    raise ValueError('archive prior verification/size conflict')
                names={c:(f'results/predictions/{c}-seed-20260921.jsonl' if family=='4b' else
                          f'full_state/qwen8_results/external-{c}/predictions.jsonl') for c in conditions}
                wanted=[n for p in names.values() for n in (p,p+'.binding.json')]
                if family=='4b':wanted.append('results/producer/run-inputs.json')
                records=read_archive_records(archive,wanted)
                if family=='4b':
                    documents=_json(records['results/producer/run-inputs.json'])['input_documents']
                    source_raw,target_raw=(_json_bytes(documents[k]) for k in ('source','heldout'))
                else:
                    for name,raw in records.items():
                        if _sha(raw)!=receipt.get('member_sha256',{}).get(name):
                            raise ValueError('selected archive member digest mismatch')
                    documents=read_archive_records(archive,['prepared/source.json','prepared/heldout.json'],
                                                   nested_member='investigator_results.tar.gz')
                    source_raw,target_raw=(documents[k] for k in ('prepared/source.json','prepared/heldout.json'))
                provenance=dict(archive=archive.name,archive_sha256=verified['sha256'],
                    archive_bytes=verified['bytes'],verification_record_sha256=_sha(verified_raw),
                    producer_receipt_sha256=_sha(receipt_raw),
                    verification='inherited prior independent archive verification; size and selected records checked, whole archive not rehashed',
                    source_records=('results/producer/run-inputs.json canonical embedded documents' if family=='4b' else
                                    'investigator_results.tar.gz:prepared/{source,heldout}.json'))
                for condition,prediction in names.items():
                    destination=Path(temporary).resolve()/condition;destination.mkdir()
                    contents=dict(source=source_raw,target=target_raw,predictions=records[prediction],binding=records[prediction+'.binding.json'])
                    entry=dict(condition=condition,provenance=dict(provenance,prediction_member=prediction))
                    for key,raw in contents.items():
                        path=destination/FILENAMES[key]
                        with path.open('xb') as stream:stream.write(raw)
                        entry[key]=path
                    candidates.append(entry)
            except (ValueError,OSError,KeyError,tarfile.TarError) as exc:
                candidates.extend(dict(condition=c,exclusion_reason='archive unavailable/incompatible: '+str(exc)) for c in conditions)
        return build_reference_manifest(bundle,candidates,output_dir)


def evaluate_references(manifest_path,bundle):
    """Reauthenticate portable retained bytes before computing separated metrics."""
    validate_campaign_bundle(bundle)
    path=Path(manifest_path).absolute();raw=_bytes(path);manifest=_json(raw)
    expected=dict(schema_version=1,method_id='leaf_cross_source_reference_v1',synthetic=bundle['synthetic'],
        source_items_sha256=bundle['source_items_sha256'],target_items_sha256=bundle['target_items_sha256'],cohort_sha256=bundle['cohort_sha256'])
    if (type(manifest) is not dict or type(manifest.get('schema_version')) is not int
            or manifest.get('synthetic') is not bundle['synthetic'] or any(manifest.get(k)!=v for k,v in expected.items())
            or type(manifest.get('included')) is not list or type(manifest.get('excluded')) is not list):
        raise ValueError('reference manifest authority mismatch')
    streams={};bindings={}
    for entry in manifest['included']:
        condition=entry.get('condition')
        if condition in streams or condition not in CONDITIONS:raise ValueError('duplicate/unknown reference')
        if set(entry.get('files',{}))!=set(FILENAMES) or set(entry.get('sha256',{}))!=set(FILENAMES):
            raise ValueError('complete reference record set required')
        inputs=dict(condition=condition)
        for key,name in entry['files'].items():
            _relative(name);target=path.parent/name
            if target.resolve()!=target or _sha(_bytes(target))!=entry['sha256'][key]:
                raise ValueError('reference record path/digest mismatch')
            inputs[key]=target
        streams[condition],bindings[condition]=_authenticate(inputs,bundle)
    conditions={}
    for condition,rows in streams.items():
        baseline=condition.replace('_lora','_pretrained') if condition.endswith('_lora') else None
        if baseline in streams:
            for key in ('model_id','model_revision','snapshot_sha256','prompt_sha256','parser_version','code_sha256s'):
                if bindings[condition][key]!=bindings[baseline][key]:raise ValueError('paired reference producer mismatch')
        conditions[condition]=evaluate(bundle['items'],rows,baseline_predictions=streams.get(baseline))
    if _bytes(path)!=raw:raise ValueError('reference manifest changed')
    return dict(status='authenticated',included=list(streams),excluded=manifest['excluded'],conditions=conditions,
        manifest_sha256=_sha(raw),record_bindings=manifest['included'],limits=manifest.get('limits'))
