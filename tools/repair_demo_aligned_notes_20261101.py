"""Reuse the tested notes-only geometry adapter after public API authorship."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT=Path('/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029')
SOURCE=Path('/Users/virayatta/Library/Application Support/Codex/artifact-sessions/exports/latest/30243e3e9f6e55ebef47efe14c777fe78a6c14ce2493291df84aa9b471edd884/LeafLab_Demo_Aligned_Notes_Fixed_20261101.pptx')
OUT=ROOT/'.codex-finalizer/LeafLab_Demo_Aligned_Print_Final_Candidate_20261101.pptx'
EXPECTED='23d8718c39bb309d6520955854a43f22629a4ea8011c7e3db69d5c0664f91bea'
if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!=EXPECTED:raise RuntimeError('Candidate changed; inspect instead of repeating')
spec=importlib.util.spec_from_file_location('leaflab_notes_geometry',Path(__file__).with_name('repair_leaflab_notes_layout_20261031.py'))
adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
adapter.TEXT_ONLY=True;adapter.PRINT_FIT=True
changed=[]
with ZipFile(SOURCE) as source,ZipFile(OUT,'x') as target:
    for info in source.infolist():
        payload=source.read(info.filename)
        if re.fullmatch(r'ppt/(notesMasters/notesMaster|notesSlides/notesSlide)\d+\.xml',info.filename):
            payload=adapter.repair(payload);changed.append(info.filename)
        target.writestr(info,payload)
with ZipFile(SOURCE) as before,ZipFile(OUT) as after:
    for name in before.namelist():
        if name not in changed:assert before.read(name)==after.read(name),name
        else:
            old=adapter.ET.fromstring(before.read(name));new=adapter.ET.fromstring(after.read(name))
            text=lambda e:[t.text or '' for t in e.findall('.//a:t',adapter.NS)]
            assert text(old)==text(new),name
print(json.dumps({'candidate':str(OUT),'changedNotesParts':len(changed),'allNonNotesPartsByteIdentical':True,'allNoteWordsUnchanged':True}))
