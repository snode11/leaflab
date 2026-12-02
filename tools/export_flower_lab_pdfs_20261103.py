"""Render the coherent Flower Lab reading edition; no models or study mutation."""
from pathlib import Path
import argparse
from export_aligned_team_pdfs_20261102 import build, register_fonts

ROOT=Path(__file__).resolve().parents[1]
PROOF=Path('/Users/virayatta/Library/Application Support/LeafLab-Flower-Lab-Team-Pack-20261103')
SHOTS=PROOF/'browser'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('target',type=Path)
    parser.add_argument('--kind',choices=['guide','qa','script'],required=True)
    parser.add_argument('--label',required=True)
    args=parser.parse_args()
    register_fonts()
    build(args.source,args.target,args.kind,args.label,
          edition='FLOWER LAB',
          footer='3 November 2026  |  Same design. Different teaching. Complete evidence.',
          subject='Matched Flowers presentation, demo and team rehearsal edition',
          proof_dir=PROOF,render_dir=ROOT/'tmp/pdfs/flower-lab-20261103',
          screenshots={key:SHOTS/(key+'.png') for key in
                       ['whole','keep-remove','common-class','captures','branches','study']})


if __name__=='__main__': main()
