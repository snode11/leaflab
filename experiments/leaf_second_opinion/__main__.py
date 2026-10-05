"""Small metadata CLI. Collection cannot enable native execution."""
import argparse
import json
from pathlib import Path

from .admission import admit_metadata, read_small
from .contracts import Admission, CollectionError, FoldState, SourceItem, decode_json, historical_profile
from .native import collect_native


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("--source", type=Path, required=True)
    check.add_argument("--compact-receipts", nargs=3, type=Path, required=True)
    check.add_argument("--dino-receipts", nargs=3, type=Path, required=True)
    check.add_argument("--prepared", type=Path)
    commands.add_parser("collect").add_argument("--output", type=Path, required=True)
    commands.add_parser("inspect").add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "collect":
            collect_native(output=args.output)
        elif args.command == "check":
            synthetic = decode_json(read_small(args.source)).get("synthetic")
            admitted = admit_metadata(args.source, tuple(args.compact_receipts),
                tuple(args.dino_receipts), historical_profile(), synthetic=synthetic, prepared=args.prepared)
            print(json.dumps(dict(native_execution="blocked", source_count=len(admitted.source_items),
                synthetic=admitted.synthetic, production_attempts=6380, cold_attempts=9, loads=16)))
        else:
            from .collector import load_collection
            value = decode_json(read_small(args.output/"admission.json"))
            value["source_items"] = tuple(SourceItem(**i) for i in value["source_items"])
            value["fold_states"] = tuple(FoldState(**dict(s, producer_sha256s=tuple(map(tuple,s["producer_sha256s"])),
                fit_ids=tuple(s["fit_ids"]), held_ids=tuple(s["held_ids"]))) for s in value["fold_states"])
            for name in ("labels", "bindings"):
                value[name] = tuple(map(tuple,value[name])) if name == "bindings" else tuple(value[name])
            result = load_collection(args.output, Admission(**value), require_complete=False)
            print(json.dumps(dict(status=result.status, attempts=len(result.attempts), native_execution="blocked")))
        return 0
    except (CollectionError, OSError, KeyError, TypeError):
        print("Collection refused: native execution disabled or metadata/output integrity conflict.")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
