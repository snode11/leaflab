"""Admitted comparison pixels only; no client paths or model execution."""
from pathlib import Path
import re

from leaflab.storage.errors import require, sanitized
from leaflab.storage.files import safe_path, read_bytes
from leaflab.storage.images import inspect_image, MAX_IMAGE
from .records import case_identifier


class InspectorPreviews:
    def __init__(self, evidence, image_root):
        self.evidence = evidence
        self.image_root = Path(image_root)

    @sanitized
    def get(self, image_id):
        case_identifier(image_id)
        member = self.evidence.preview_member(image_id)
        require(type(member) is dict and set(member) == {'relative_path', 'image_sha256'},
                'Preview membership is unavailable.', 'integrity')
        relative, digest = member['relative_path'], member['image_sha256']
        require(type(relative) is str and bool(relative) and '\\' not in relative
                and '\x00' not in relative and not Path(relative).is_absolute()
                and '..' not in Path(relative).parts, 'Unsafe preview path.', 'unsafe_path')
        require(type(digest) is str and re.fullmatch('[0-9a-f]{64}', digest), 'Invalid preview identity.', 'integrity')
        root = safe_path(self.image_root)
        path = safe_path(root/relative)
        require(path.is_relative_to(root), 'Preview escapes the retained root.', 'unsafe_path')
        data = read_bytes(path, MAX_IMAGE, digest)
        return inspect_image(data)[3]
