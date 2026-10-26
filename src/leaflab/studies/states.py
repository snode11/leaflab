"""Independent archival/model, inference, study and verification state dimensions."""
from pathlib import Path
from .importer import catalog, pin, read, safe_bytes


def artifact_state(project):
    root=Path(project)/'outputs/preservation/leaflab_recognition_55581615_20261014'
    receipt=root/'final-mac-readback.json';archive=root/'leaflab-recognition-final7-20261014.tar'
    if not receipt.exists() or not archive.exists():return dict(status='missing',scope='Saved recognition archive unavailable here.')
    try:
        if pin(safe_bytes(receipt))['sha256']!='e0fefc3bcad9d485edd2b1056f09b4cfc4760676f8931f70ff5ec72cd9522446':raise ValueError()
        if archive.is_symlink() or archive.resolve()!=archive.absolute() or archive.stat().st_size!=41492480:raise ValueError()
        value=read(receipt)
        if value['result']!='every_member_size_and_sha256_pass':raise ValueError()
        return dict(status='available',scope='Saved in the verified 14 October archive; not loaded for inference. Archive bytes are not rehashed on page load.')
    except (OSError,ValueError,KeyError):return dict(status='verification_failed',scope='Saved artifact metadata failed verification.')


def readiness(project,backend):
    records=catalog(project)['records']
    current=next((r for r in records if r['study']=='balanced_v2'),None)
    return dict(backend,model_artifact=artifact_state(project),
        study=dict(id='balanced_v2',status=current['status'] if current else 'awaiting'),
        evidence=current['evidence'] if current else dict(status='unverified'))
