import hashlib
import io

import pytest
from PIL import Image

from leaflab.inspector.previews import InspectorPreviews
from leaflab.storage import StorageError


class Evidence:
    def preview_member(self, image_id):
        assert image_id in ('a'*32, 'plantcity-0000')
        return self.member


def test_authenticated_preview_sanitized_and_missing_or_changed_refuses(tmp_path):
    stream = io.BytesIO(); Image.new('RGB', (20, 20), 'green').save(stream, 'PNG')
    data = stream.getvalue(); path = tmp_path/'image.png'; path.write_bytes(data)
    evidence = Evidence()
    evidence.member = dict(relative_path='image.png', image_sha256=hashlib.sha256(data).hexdigest())
    previews = InspectorPreviews(evidence, tmp_path)
    assert previews.get('a'*32).startswith(b'\xff\xd8')
    path.write_bytes(b'changed')
    with pytest.raises(StorageError): previews.get('a'*32)
    path.unlink()
    with pytest.raises(StorageError): previews.get('a'*32)


@pytest.mark.parametrize('relative', ['../image.png', '/image.png', 'link/image.png'])
def test_traversal_and_symlink_refused(tmp_path, relative):
    (tmp_path/'link').symlink_to(tmp_path, target_is_directory=True)
    evidence = Evidence(); evidence.member = dict(relative_path=relative, image_sha256='a'*64)
    with pytest.raises(StorageError): InspectorPreviews(evidence, tmp_path).get('a'*32)


def test_oversized_and_hardlinked_pixels_refused(tmp_path):
    import os
    path = tmp_path/'image.png'
    path.write_bytes(b'x'*(8*1024**2+1))
    evidence = Evidence(); evidence.member = dict(relative_path='image.png', image_sha256='a'*64)
    with pytest.raises(StorageError): InspectorPreviews(evidence, tmp_path).get('a'*32)
    path.write_bytes(b'x'); os.link(path, tmp_path/'second.png')
    with pytest.raises(StorageError): InspectorPreviews(evidence, tmp_path).get('a'*32)


def test_preview_accepts_exact_admitted_nonhex_case_identity(tmp_path):
    stream = io.BytesIO(); Image.new('RGB', (10, 10)).save(stream, 'JPEG')
    data = stream.getvalue(); (tmp_path/'image.jpg').write_bytes(data)
    evidence = Evidence(); evidence.member = dict(relative_path='image.jpg', image_sha256=hashlib.sha256(data).hexdigest())
    assert InspectorPreviews(evidence, tmp_path).get('plantcity-0000').startswith(b'\xff\xd8')
