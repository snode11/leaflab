"""Detach an approved automatic queue from the terminal. No provider operations."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from .automatic_queue import load_config, plan
from .launch import detach


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    args=parser.parse_args()
    config_path=Path(args.config).resolve(strict=True)
    config=load_config(config_path)
    status=plan(config)
    if not status['ready_to_launch']:
        print(json.dumps(status,indent=2))
        return 2
    import torch
    if not torch.cuda.is_available():
        parser.error('CUDA unavailable; this command does not start a rental')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log=Path(config['output'])/'state'/f'launch-{stamp}.log'
    process=detach([sys.executable,'-m','experiments.leaf_reference.automatic_queue',
                    '--config',str(config_path),'--run'],log)
    print(json.dumps(dict(pid=process.pid,log=str(log)),indent=2))
    print('Detached from SSH; check queue-state.json for progress. Job exit does not stop provider billing.')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
