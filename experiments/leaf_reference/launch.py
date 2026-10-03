"""Start an approved headless queue detached from SSH; never start a cloud instance."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from .queue import plan


def detach(argv, log):
    """Exclusive log, no terminal input, and a new OS session (Linux/macOS)."""
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open('xb') as stream:
        return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stream,
                                stderr=subprocess.STDOUT, start_new_session=True,
                                close_fds=True, env={**os.environ, 'PYTHONUNBUFFERED': '1'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    config_path = Path(args.config).resolve(strict=True)
    config = json.loads(config_path.read_text())
    readiness = plan(config)
    if not readiness['ready_to_launch']:
        print(json.dumps(readiness, indent=2))
        return 2
    import torch
    if not torch.cuda.is_available():
        parser.error('CUDA is unavailable; this command belongs on the already-started GPU instance.')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log = Path(config['output']) / 'state' / f'launch-{stamp}.log'
    process = detach([sys.executable, '-m', 'experiments.leaf_reference.queue',
                      '--config', str(config_path), '--run'], log)
    print(json.dumps({'pid': process.pid, 'log': str(log),
                      'note': 'Detached process launched; inspect queue-state.json and log for acceptance/completion.'}, indent=2))
    print('Closing SSH does not stop this process. Ending a job does NOT stop provider billing.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
