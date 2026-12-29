"""Scheduling for the parallel test suite."""


def pytest_collection_modifyitems(config, items):
    # Give each audit pipeline its own initial work unit before the short tests.
    # Keep the default serial order and other xdist schedulers unchanged.
    if getattr(config.option, "loadgroup", False):
        audits = {"test_synthetic_pipeline_matches_server_exactly", "test_without_return_preserves_existing_bytes"}
        items.sort(key=lambda item: item.name not in audits)
