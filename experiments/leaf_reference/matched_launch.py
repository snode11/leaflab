"""Detach one matched continuation on the existing GPU; never rent an instance."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from .launch import detach
from .matched_queue import load_config,plan


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',required=True)
    args=parser.parse_args(argv);path=Path(args.config).resolve(strict=True)
    config=load_config(path);status=plan(config)
    if not status['ready_to_launch']:
        print(json.dumps(status,indent=2));return 2
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported(): parser.error('existing CUDA/BF16 GPU required')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log=Path(config['output'])/'state'/f'launch-{stamp}.log'
    process=detach([sys.executable,'-m','experiments.leaf_reference.matched_queue','--config',str(path),'--run'],log)
    print(json.dumps(dict(pid=process.pid,log=str(log)),indent=2))
    print('Detached from SSH; inspect queue-state.json. Application exit does not stop provider billing.')
    return 0


if __name__=='__main__': raise SystemExit(main())
