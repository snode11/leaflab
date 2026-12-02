"""Verify the real screenshots and create one portable Markdown sharing pack."""
from pathlib import Path
import hashlib
import json
import re
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image

ROOT=Path('/Users/virayatta/Downloads/LeafLab_Demo_Step_by_Step_2026-11-01')
OUT=ROOT.with_suffix('.zip')
MD=ROOT/'LeafLab_Demo_Step_by_Step.md'
sha=lambda data:hashlib.sha256(data).hexdigest()

def main():
    if OUT.exists():
        raise RuntimeError('Sharing pack exists; inspect it instead of overwriting')
    text=MD.read_text()
    images=re.findall(r'!\[[^\]]*\]\(([^)]+)\)',text)
    assert len(images)==19 and len(set(images))==19
    frames=[]
    for link in images:
        path=Path(link)
        assert path.parent==ROOT/'screenshots' and path.is_file() and not path.is_symlink()
        with Image.open(path) as image:
            image.load()
            assert image.format=='PNG' and image.width>=1200 and image.height>=700
            frames.append({'name':str(path.relative_to(ROOT)),'width':image.width,
                           'height':image.height,'bytes':path.stat().st_size,
                           'sha256':sha(path.read_bytes())})
    for term in ('0:00–0:45','0:45–1:50','1:50–2:30','2:30–3:25','3:25–4:10','4:10–5:00',
                 'flowers-74','flowers-4','3b299353','c22cf83b','50.01%','49.98%',
                 '86.8187%','91.2143%','4.40','1,182','417','18,447','slide 42'):
        assert term in text,term
    portable=text.replace(str(ROOT/'screenshots')+'/', 'screenshots/')
    assert str(ROOT) not in portable
    payloads={'LeafLab_Demo_Step_by_Step.md':portable.encode(),
              'README.txt':(ROOT/'README.txt').read_bytes()}
    payloads.update({f['name']:(ROOT/f['name']).read_bytes() for f in frames})
    manifest={'schema':'leaflab.presenter-screenshot-guide.v1','date':'2026-11-01',
              'screenshots':frames,'all_screenshots_real_app':True,
              'new_inference_for_guide':0,'training_for_guide':0,
              'files':{n:{'bytes':len(b),'sha256':sha(b)} for n,b in payloads.items()}}
    payloads['MANIFEST.json']=json.dumps(manifest,indent=2).encode()
    with ZipFile(OUT,'x',compression=ZIP_DEFLATED,compresslevel=6) as archive:
        for name,raw in payloads.items():archive.writestr(ROOT.name+'/'+name,raw)
    with ZipFile(OUT) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist())==22
        for name,raw in payloads.items():assert archive.read(ROOT.name+'/'+name)==raw
        archived=archive.read(ROOT.name+'/LeafLab_Demo_Step_by_Step.md').decode()
        links=re.findall(r'!\[[^\]]*\]\(([^)]+)\)',archived)
        for link in links:assert ROOT.name+'/'+link in archive.namelist()
    print(json.dumps({'markdown':str(MD),'screenshots':19,'all_images_fully_decoded':True,
                      'portable_image_links':True,'archive':str(OUT),'members':22,
                      'bytes':OUT.stat().st_size,'sha256':sha(OUT.read_bytes()),
                      'zip_integrity_and_payload_readback':True}))

if __name__=='__main__':main()
