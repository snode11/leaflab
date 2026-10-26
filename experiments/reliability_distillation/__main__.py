"""Offline synthetic example; --help is standard-library-only."""
import argparse
from pathlib import Path
import sys


def main(argv=None):
    parser = argparse.ArgumentParser(description='Synthetic CPU reliability prototype; no production admission.')
    parser.add_argument('--output', type=Path, required=True, help='new absolute generated-output directory')
    parser.add_argument('--epochs', type=int, default=20, help='synthetic training ceiling (1..200)')
    args = parser.parse_args(argv)
    if not args.output.is_absolute() or args.output.exists():
        parser.error('output must be absolute and not already exists')
    if not 1 <= args.epochs <= 200:
        parser.error('epochs must be between 1 and 200')
    from .synthetic import run_synthetic
    from leaflab.reliability.contracts import ReliabilityError
    try:
        report = run_synthetic(args.output, epochs=args.epochs)
    except (ReliabilityError, OSError):
        print('synthetic prototype failed; partial artifacts preserved, not admitted', file=sys.stderr)
        return 2
    print(report['notice'])
    print(f"72 inputs; {report['fit_rows']} generated fitting rows; zero teacher calls; saved and reloaded")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
