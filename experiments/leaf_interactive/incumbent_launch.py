"""Explicit accepted-incumbent launch; no DINO classifier or automatic fallback."""

import argparse
import re
import socket


def load_runtime(manifest_path, *, expected_sha256):
    """Return (Session, opaque reference-byte resolver) for server or measurement."""
    if type(expected_sha256) is not str or not re.fullmatch('[0-9a-f]{64}', expected_sha256):
        raise ValueError('External lowercase manifest SHA-256 required.')
    from .incumbent import validate_incumbent_manifest, IncumbentAdapter, DinoReferences
    manifest = validate_incumbent_manifest(manifest_path, expected_sha256=expected_sha256)
    from .references import load_reference_bank, _document
    reference = manifest['reference']
    bank = load_reference_bank(manifest['source_manifest']['path'], reference['index']['path'],
        source_sha256=manifest['source_manifest']['sha256'], index_sha256=reference['index']['sha256'],
        encoder_identity=reference['encoder_identity'], preprocess_identity=reference['preprocess_identity'])
    source = _document(manifest['source_manifest']['path'], manifest['source_manifest']['sha256'])
    records = {row['image_id']: row for row in source['items'] if row['split'] == 'train'}
    import torch
    torch.set_num_threads(2)
    from experiments.leaf_reference.cross_source_train import load_cross_source
    from experiments.leaf_refinement.assets import load_encoder, read_bytes
    from experiments.leaf_reference.data import safe_image_path
    model, metadata = load_cross_source(manifest['classifier']['checkpoint']['path'], device='cpu')
    encoder, identity = load_encoder(reference['admission']['path'])
    if identity != reference['encoder_identity']:
        raise ValueError('Retrieval encoder differs from admitted index.')
    adapter = IncumbentAdapter(model, metadata, DinoReferences(encoder, identity))
    from .session import Session
    session = Session(adapter, bank)

    def reference_bytes(image_id):
        if type(image_id) is not str or image_id not in records:
            raise ValueError('Unknown training reference.')
        return read_bytes(safe_image_path(records[image_id], manifest['image_root']), maximum=8 * 2**20)
    return session, reference_bytes


def build_server(manifest_path, manifest_sha256, *, port=8769):
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('Invalid local port.')
    failed = False
    try:
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))
    except OSError:
        failed = True
    if failed:
        raise ValueError('Loopback port is unavailable.')
    session, resolver = load_runtime(manifest_path, expected_sha256=manifest_sha256)
    from .app import make_server
    return make_server(session, port=port, reference_loader=resolver)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Leaf Investigator using the accepted ten-view incumbent.')
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--port', type=int, default=8769)
    args = parser.parse_args(argv)
    server = None
    try:
        server = build_server(args.manifest, args.manifest_sha256, port=args.port)
        print(f'Leaf Investigator: http://127.0.0.1:{server.server_port}', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except Exception:
        print('Incumbent startup failed: check admitted manifest, existing assets and local port.')
        return 2
    finally:
        if server is not None:
            server.server_close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
