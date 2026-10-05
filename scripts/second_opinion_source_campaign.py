"""Inactive source-study entrypoint; explicit independently pinned authority required."""
import sys

# The admitted payload is immutable even for an ordinary invocation without -B.
sys.dont_write_bytecode = True

import argparse
from pathlib import Path

# Only this package's own code roots, never a historical checkout fallback.
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]


def main(argv=None):
    from experiments.leaf_second_opinion.contracts import CollectionError, canonical_bytes
    from experiments.leaf_second_opinion.source_campaign import (
        CampaignFailure, FAILURE_STAGES, CLEANUP_STAGES, validate_lifecycle,
        inspect_campaign, run_source_campaign, verify_source_run,
    )
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('check','run'):
        command = commands.add_parser(name)
        command.add_argument('--package-root',type=Path,required=True)
        command.add_argument('--run-manifest',type=Path,required=True)
        command.add_argument('--approval',type=Path,required=True)
        command.add_argument('--expected-approval-sha256',required=True)
    commands.add_parser('inspect').add_argument('--output',type=Path,required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'inspect': result = inspect_campaign(args.output)
        elif args.command == 'check':
            context = verify_source_run(args.run_manifest,args.approval,args.expected_approval_sha256,
                                        package_root=args.package_root)
            result = dict(identity=dict(context.identity),native_execution='not_started',
                          assets_verified=False,runtime_verified=False,loads=16,attempts=6389,fits=252)
        else:
            result = run_source_campaign(args.package_root,args.run_manifest,args.approval,args.expected_approval_sha256)
        sys.stdout.buffer.write(canonical_bytes(result))
        return 0
    except (CollectionError,OSError,KeyError,TypeError,ValueError) as error:
        print('Source campaign refused; preserve partial evidence. No retry or authority inferred.',file=sys.stderr)
        if (type(error) is CampaignFailure and error.stage in FAILURE_STAGES
                and error.cleanup_stage in CLEANUP_STAGES):
            print(f'stage={error.stage}; cleanup={error.cleanup_stage}', file=sys.stderr)
            if error.lifecycle is not None:
                try:
                    detail = validate_lifecycle(error.lifecycle)
                except CollectionError:
                    return 3
                print(f"phase={detail['phase']}; reason={detail['reason']}", file=sys.stderr)
        return 3


if __name__ == '__main__':
    raise SystemExit(main())
