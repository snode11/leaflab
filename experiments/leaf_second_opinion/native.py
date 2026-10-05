"""The native boundary remains closed until separate asset/resource authority."""
from .contracts import CollectionError, historical_profile


class NativeExecutionBlocked(CollectionError):
    pass


def describe_native_profile():
    return dict(profile=historical_profile(), native_execution="blocked",
                reason="exact assets, faithful DINO admission and native resource authority required")


def collect_native(*, package_root=None, run_manifest=None, approval_path=None,
                   expected_approval_sha256=None, cancel=lambda:False, **kwargs):
    if kwargs or any(value is None for value in (
            package_root,run_manifest,approval_path,expected_approval_sha256)):
        raise NativeExecutionBlocked("native execution requires exact independent run authority")
    from .source_campaign import run_source_campaign
    return run_source_campaign(package_root,run_manifest,approval_path,
                               expected_approval_sha256,cancel=cancel)
