"""Insert Artifact Tool's text notes while keeping all other source bytes.

This does not author OOXML. It copies the fifty already-authored note parts and
retains the original visual objects, relationships, workbook, media and layout.
"""
from copy import copy
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile


def preserve(source_path, authored_path, output_path, expected_sha):
    if output_path.exists() or output_path.resolve() in {source_path.resolve(), authored_path.resolve()}:
        raise RuntimeError('Use a new private packaging destination')
    assert hashlib.sha256(source_path.read_bytes()).hexdigest() == expected_sha
    with ZipFile(source_path) as source, ZipFile(authored_path) as authored:
        note_names = {name for name in source.namelist() if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', name)}
        authored_names = {name for name in authored.namelist() if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', name)}
        assert len(note_names) == 50 and note_names == authored_names
        notes = {name: authored.read(name) for name in note_names}
        # Source relationship files remain unchanged. New relationship-bearing
        # content would need a different reviewed workflow, not a silent merge.
        if any(re.search(rb'\br:(?:id|embed|link)\s*=', payload) for payload in notes.values()):
            raise ValueError('Authored notes introduce relationship references; stop and review')
        with ZipFile(output_path, 'x') as output:
            for entry in source.infolist():
                output.writestr(copy(entry), notes.get(entry.filename, source.read(entry.filename)))
        with ZipFile(output_path) as output:
            assert output.namelist() == source.namelist()
            for name in source.namelist():
                expected = notes[name] if name in note_names else source.read(name)
                assert output.read(name) == expected, name
        return {'notesReplaced': len(note_names), 'otherPartsRetained': len(source.namelist()) - len(note_names), 'allOtherPartsByteIdentical': True}


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit('Usage: source.pptx authored-notes.pptx output.pptx expected-source-sha256')
    print(json.dumps(preserve(*map(Path, sys.argv[1:4]), sys.argv[4])))
