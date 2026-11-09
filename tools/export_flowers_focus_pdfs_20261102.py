"""Flowers-only reading pack, using the reviewed native-text PDF renderer."""
from pathlib import Path
import argparse

from export_aligned_team_pdfs_20261102 import build, register_fonts

ROOT=Path(__file__).resolve().parents[1]
PROOF=Path('/Users/virayatta/Library/Application Support/LeafLab-Flowers-Focus-Team-Pack-20261102')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('target',type=Path)
    parser.add_argument('--kind',choices=['guide','qa','script'],required=True)
    parser.add_argument('--label',required=True)
    args=parser.parse_args()
    register_fonts()
    build(args.source,args.target,args.kind,args.label,
          edition='FLOWERS FOCUS',
          footer='2 November 2026  |  Same student design. Different teaching. Complete evidence.',
          subject='Flowers-only presentation and team rehearsal, 2 November 2026',
          proof_dir=PROOF,render_dir=ROOT/'tmp/pdfs/flowers-focus-20261102')


if __name__=='__main__':
    main()
