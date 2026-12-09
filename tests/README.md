# Test Layout

| Directory | Coverage |
| --- | --- |
| [`ravd/`](ravd/) | Core RAVD losses, objectives, weights, views, datasets, splits, students, teacher fitting, evaluation, statistics, selection, configs, and training. Shared synthetic builders live in [`ravd/_support.py`](ravd/_support.py). |
| [`repo/`](repo/) | Git storage guardrail checks ([`test_storage_guard.py`](repo/test_storage_guard.py)), paper checks ([`test_paper_check.py`](repo/test_paper_check.py)), and multi-GPU pool scheduler tests ([`test_gpu_pool.py`](repo/test_gpu_pool.py)). |
