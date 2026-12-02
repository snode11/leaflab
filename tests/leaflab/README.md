# LeafLab tests

During pytest collection, `conftest.py` adds `tests/leaflab/` and its area folders, including `_support/`, to `sys.path` so tests can import helpers and other test modules by bare name.

| Folder | Coverage |
| --- | --- |
| [_support/](_support/) | Shared fixtures, generated inputs, QA servers, and browser acceptance scripts. |
| [app/](app/) | Storage, backup and restore, jobs, HTTP serving, the launcher, and app packaging. |
| [assistant/](assistant/) | Assistant records, retrieval, image audits, and visual description comparisons. |
| [audit/](audit/) | Evidence audits, annotations, automatic mask checks, and audit packages. |
| [curation/](curation/) | Collection features, record storage, item selection, and exports. |
| [demo/](demo/) | Demo services and routes, field guides, context trials, and tomato studies. |
| [descriptions/](descriptions/) | Uploaded-image description jobs, their records, API, and backups. |
| [evidence/](evidence/) | Decision evidence, collections, persistence, the evidence lens, and the workbench backend. |
| [inspector/](inspector/) | Inspector records, evidence, previews, exports, and API routes. |
| [presenter/](presenter/) | Static demo assets, presenter bundles, journeys, and workbench staging and serving. |
| [quality/](quality/) | Evaluation pools, judging, scoring, and the quality runner. |
| [recognition/](recognition/) | Prediction contracts, recognition runs, comparisons, diagnostics, and restart behavior. |
| [research/](research/) | Study imports, research catalogs and snapshots, completion records, and teaching cases. |
| [selective/](selective/) | Selective prediction policies, runtime, saved records, evaluation, and validation. |
| [testbench/](testbench/) | Testbench runs, comparisons, records, backups, exports, and API routes. |
| [web/](web/) | JavaScript client behavior, views, controllers, navigation, and dashboard interactions. |
