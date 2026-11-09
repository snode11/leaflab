"""Reuse the established notes-geometry adapter, without changing note words."""
import importlib.util
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile


def main():
    source, destination = map(Path, sys.argv[1:])
    if source.resolve() == destination.resolve() or destination.exists():
        raise RuntimeError("Use a new private notes-adapted destination")
    spec = importlib.util.spec_from_file_location(
        "leaflab_notes_geometry",
        Path(__file__).with_name("repair_leaflab_notes_layout_20261031.py"),
    )
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    adapter.TEXT_ONLY = True
    adapter.PRINT_FIT = True
    changed = []
    with ZipFile(source) as before, ZipFile(destination, "x") as after:
        for entry in before.infolist():
            payload = before.read(entry.filename)
            if re.fullmatch(
                r"ppt/(notesMasters/notesMaster|notesSlides/notesSlide)\d+\.xml",
                entry.filename,
            ):
                original = adapter.ET.fromstring(payload)
                payload = adapter.repair(payload)
                repaired = adapter.ET.fromstring(payload)
                words = lambda tree: [
                    t.text or "" for t in tree.findall(".//a:t", adapter.NS)
                ]
                assert words(original) == words(repaired), entry.filename
                changed.append(entry.filename)
            after.writestr(entry, payload)
    with ZipFile(source) as before, ZipFile(destination) as after:
        for name in before.namelist():
            if name not in changed:
                assert before.read(name) == after.read(name), name
    print(json.dumps({"notesParts": len(changed), "nonNotesByteIdentical": True}))


if __name__ == "__main__":
    main()
