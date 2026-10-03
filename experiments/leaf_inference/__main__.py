"""Offline image/folder predictions; explicit model, fresh output, no downloads."""
import argparse
import json
from pathlib import Path
import sys


def main(argv=None, *, root=None, backend_factory=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', required=True, choices=('dino', 'compact'))
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args(argv)
    from .workflow import run_prediction
    try:
        summary = run_prediction(args.model, args.input, args.output,
                                 root=Path(__file__).resolve().parents[2] if root is None else root,
                                 backend_factory=backend_factory)
        print(json.dumps(summary, sort_keys=True))
        return 1 if summary['error'] else 0
    except KeyboardInterrupt:
        print('Interrupted; preserve any partial output without summary.json.', file=sys.stderr)
        return 130
    except Exception as error:
        print(f'Prediction failed ({type(error).__name__}): {error}. '
              'No completed run is claimed; preserve partial output and use a fresh path.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
