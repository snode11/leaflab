"""Offline kit checks; future single-run command requires separate human release."""
import argparse
from pathlib import Path

from experiments.leaf_second_opinion import cuda_kit
from experiments.leaf_second_opinion.contracts import CollectionError, canonical_bytes
from experiments.leaf_second_opinion.cuda_monitor import SupervisionUnavailable


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command',required=True)
    for name in ('check','run'):
        command=sub.add_parser(name)
        command.add_argument('--kit-root',type=Path,required=True)
        command.add_argument('--manifest',type=Path,required=True)
        command.add_argument('--approval',type=Path,required=True)
        if name == 'run': command.add_argument('--asset-root',type=Path,required=True)
    inspect=sub.add_parser('inspect')
    inspect.add_argument('--output-root',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='check':
            admitted=cuda_kit.read_run_manifest(args.manifest,args.approval)
            result=cuda_kit.check_kit(args.kit_root,admitted['manifest'])
        elif args.command=='inspect': result=cuda_kit.inspect_run(args.output_root)
        else: result=cuda_kit.run_validation(args.kit_root,args.asset_root,args.manifest,args.approval)
    except SupervisionUnavailable as error:
        print(canonical_bytes(dict(status='unknown',cleanup=error.cleanup,
              error='supervision_unavailable_no_retry')).decode(),end='')
        return 2
    except (CollectionError,OSError):
        print('CUDA validation refused; preserve existing evidence, no automatic retry.')
        return 2
    print(canonical_bytes(result).decode(),end='')
    return 0 if result.get('status','checked') not in ('failed','unknown','refused') else 1


if __name__=='__main__':
    raise SystemExit(main())
