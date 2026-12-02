# Test layout

| Directory | Coverage |
| --- | --- |
| [ravd/](ravd/) | Core RAVD losses, objectives, weights, views, datasets, splits, students, teacher fitting, evaluation, statistics, selection, configs, and training. Shared synthetic builders live in [ravd/_support.py](ravd/_support.py). |
| [leaflab/](leaflab/README.md) | Core LeafLab application server, storage, jobs, recognition geometry/model, and prediction contract tests. |
| [leaf_reference/](leaf_reference/) | Deployment HTTP app (`test_deployment_app.py`) and CPU benchmark wrapper (`test_deployment_cpu.py`). |
| [repo/](repo/) | The `project.py` CLI entry point (`test_project.py`) and Git storage guard (`test_storage_guard.py`). |
