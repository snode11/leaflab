"""Check saved preview geometry and appearance against the original artwork.

Independent image resamplers need not produce identical preview pixels. These
numeric gates catch gross substitution, cropping, blank pages or extra overlays;
they do not replace individual human-scale visual inspection.
"""

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


BUILD=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    manifest=json.loads((BUILD/'exact-expert-artwork/manifest.json').read_bytes())
    audit=json.loads((BUILD/'saved-fidelity-audit.json').read_bytes())
    batches=[json.loads((BUILD/f'render-batch-{part}.json').read_bytes()) for part in ['05-16','17-28','29-40']]
    directories={x['outputDirectory'] for x in batches}
    assert len(directories)==1
    render_dir=Path(directories.pop())
    assert all(x['stateVersion']==23 for x in batches)
    assert audit['count']==40 and audit['mainSlides']==34 and audit['hiddenBackups']==6
    assert len(audit['notes'])==40 and len(set(audit['slideIds']))==40
    before=json.loads((BUILD/'pre-fidelity-slides.json').read_bytes())
    assert audit['slideIds']==[s['aid'] for s in before]
    assert [p['number'] for p in audit['pages'] if p['hidden']]==list(range(35,41))
    assert sha(Path(manifest['source']).read_bytes())==manifest['source_sha256']
    rows=[]
    for row in manifest['slides']:
        n=row['number']
        art_body=Path(row['path']).read_bytes()
        assert sha(art_body)==row['sha256']
        with Image.open(row['path']) as image:
            original=image.convert('RGB')
        assert sha(original.tobytes())==row['pixels_sha256']
        frame=row['frame']
        expected=original.transform((1280,720),Image.Transform.AFFINE,
            (original.width/frame['width'],0,-frame['left']*original.width/frame['width'],
             0,original.height/frame['height'],-frame['top']*original.height/frame['height']),
            resample=Image.Resampling.BICUBIC,fillcolor='#F4F1E8')
        path=render_dir/f'slide-{n}.png'
        with Image.open(path) as image:
            image.load()
            assert image.size==(1280,720)
            rendered=image.convert('RGB')
        stats=ImageStat.Stat(ImageChops.difference(expected,rendered))
        mae=sum(stats.mean)/3
        rmse=(sum(x*x for x in stats.rms)/3)**.5
        assert mae<3 and rmse<6,(n,mae,rmse)
        actual=audit['pages'][n-1]['frame']
        assert all(abs(actual[k]-frame[k])<=.0002 for k in frame)
        rows.append(dict(number=n,path=str(path),sha256=sha(path.read_bytes()),
                         dimensions=[1280,720],mean_absolute_error=mae,root_mean_square_error=rmse,
                         frame_matches_original=True,artwork_sha256=row['sha256']))
    outline=json.loads((BUILD/'outline.json').read_bytes())
    assert outline['narration_seconds']==1020 and outline['demo_seconds']==300
    assert outline['handover_seconds']==60 and outline['target_seconds']==1380
    result=dict(count=40,source_sha256=manifest['source_sha256'],state_version=23,
                original_pixels_verified=True,slide_ids_preserved=True,all_notes_present=True,
                visible=34,hidden_backups=6,narration_seconds=1020,demo_seconds=300,
                handover_seconds=60,total_seconds=1380,
                rendered_pages=rows,max_preview_mae=max(x['mean_absolute_error'] for x in rows),
                max_preview_rmse=max(x['root_mean_square_error'] for x in rows),
                physical_projector_or_human_rehearsal_verified=False,
                preview_numeric_check_is_not_a_substitute_for_visual_review=True)
    destination=BUILD/'render-fidelity-verification.json'
    with destination.open('x') as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps({k:v for k,v in result.items() if k!='rendered_pages'},indent=2))


if __name__=='__main__':
    main()
