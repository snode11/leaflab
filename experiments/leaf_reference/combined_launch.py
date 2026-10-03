"""Detach the approved combined source queue; never rent or start an instance."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from .combined_queue import load_config, plan
from .launch import detach


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True)
    args = parser.parse_args(argv)
    config_path = Path(args.config).resolve(strict=True)
    config = load_config(config_path)
    status = plan(config)
    if not status['ready_to_launch']:
        print(json.dumps(status,indent=2))
        return 2
    import torch
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        parser.error('CUDA/BF16 unavailable; this command does not start a rental')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log = Path(config['output'])/'state'/f'launch-{stamp}.log'
    process = detach([sys.executable,'-m','experiments.leaf_reference.combined_queue',
                      '--config',str(config_path),'--run'],log)
    print(json.dumps(dict(pid=process.pid,log=str(log)),indent=2))
    print('Detached from SSH; inspect state/queue-state.json for actual acceptance and progress.')
    print('The queue lock prevents competing jobs. Application exit does not stop provider billing.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
