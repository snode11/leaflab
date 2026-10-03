"""Explicit admitted deployment launcher; imports alone perform no operations."""

import argparse
import re
import socket


def build_server(manifest_path, manifest_sha256, *, port=8769):
    """Verify the source-gated deployment before loading one CPU predictor."""
    if type(manifest_sha256) is not str or not re.fullmatch('[0-9a-f]{64}', manifest_sha256):
        raise ValueError('An external lowercase SHA-256 manifest digest is required.')
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('Invalid loopback port.')
    # Refuse an existing service before any model/deployment import. The final
    # server bind also refuses a race; it never kills or takes over a service.
    failed = False
    try:
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))
    except OSError:
        failed = True
    if failed:
        raise ValueError('Loopback port is unavailable.')

    from experiments.leaf_refinement.deployment import validate_deployment
    manifest = validate_deployment(manifest_path, expected_sha256=manifest_sha256)

    from .references import _document, load_reference_bank
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY, load_predictor
    bank = load_reference_bank(manifest['source_manifest']['path'], manifest['reference_index']['path'],
        source_sha256=manifest['source_manifest']['sha256'],
        index_sha256=manifest['reference_index']['sha256'],
        encoder_identity=manifest['admission']['encoder_identity'],
        preprocess_identity=PREPROCESS_IDENTITY)
    source = _document(manifest['source_manifest']['path'], manifest['source_manifest']['sha256'])
    records = {row['image_id']: row for row in source['items'] if row['split'] == 'train'}

    import torch
    torch.set_num_threads(2)
    selected = manifest['heads'][manifest['selected_arm']]
    predictor = load_predictor(manifest['admission']['path'], selected['directory'], allow_engineering=False)
    description = predictor.describe()
    if (description['model_identity'] != selected['model_identity']
            or description['model_identity']['encoder'] != manifest['admission']['encoder_identity']
            or description['preprocess_identity'] != PREPROCESS_IDENTITY):
        raise ValueError('Loaded predictor identity differs from admitted deployment.')

    from .adapter import MAX_IMAGE_BYTES, ModelAdapter
    from .app import make_server
    from .session import Session
    from experiments.leaf_reference.data import safe_image_path
    import os
    import stat

    def reference_bytes(image_id):
        if type(image_id) is not str or image_id not in records:
            raise ValueError('Unknown admitted reference.')
        path = safe_image_path(records[image_id], manifest['image_root'])
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_IMAGE_BYTES:
                raise ValueError('Invalid reference image bounds.')
            with os.fdopen(fd, 'rb', closefd=False) as stream:
                return stream.read(MAX_IMAGE_BYTES + 1)
        finally:
            os.close(fd)

    return make_server(Session(ModelAdapter(predictor), bank), port=port, reference_loader=reference_bytes)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Local inspection from an explicitly admitted trained deployment.')
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--port', type=int, default=8769)
    args = parser.parse_args(argv)
    server = None
    try:
        server = build_server(args.manifest, args.manifest_sha256, port=args.port)
        print(f'Local research inspection: http://127.0.0.1:{server.server_port}', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except Exception:
        print('Inspection startup failed: check admitted deployment, hashes and local port.')
        return 2
    finally:
        if server is not None:
            server.server_close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
