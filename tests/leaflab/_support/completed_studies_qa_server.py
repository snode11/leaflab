"""A-049 test-only saved-JSON QA server; no worker or model/image routes.

Run with PYTHONPATH=src and the existing Python. The ordinary static application
and completed-study API are real. Health is explicitly generated/offline; all
other retained image/workbench and native-job routes are refused by this harness.
It is not imported by the shipped launcher.
"""
import argparse
import builtins
import json
from pathlib import Path
import tempfile


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--inference-state", choices=("offline", "inference_failed"), default="offline")
    parser.add_argument("--evidence-state", choices=("retained", "missing", "corrupt"), default="retained")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535")

    # Guard before importing the app, including any future accidental eager ML.
    original_import = builtins.__import__
    def metadata_import(name, *positional, **keywords):
        if name.split(".")[0] in {"torch", "torchvision", "transformers", "numpy", "PIL", "faiss", "open_clip"}:
            raise RuntimeError("Optional/native imports are forbidden in saved-JSON QA")
        return original_import(name, *positional, **keywords)
    builtins.__import__ = metadata_import
    from leaflab.app.server import Handler, RequestError, make_server
    from leaflab.app.recognition import RecognitionService
    from leaflab.storage import Store

    class SavedOnlyHandler(Handler):
        def route(self, path, query, body):
            if self.command == "GET" and path == "/api/health":
                self.send(200, {
                    "qa_only": True, "storage": self.server.store.health(),
                    "models": {key: {"ready": False, "status": "unavailable",
                        "reason": "Saved-JSON QA: no model worker"} for key in ("compact", "dino")},
                    "app_version": "1.0.0", "controller_error": None,
                    "model_worker_busy": False, "running_jobs": []})
                return
            allowed = (path in {"/api/cases", "/api/jobs", "/api/recognition/readiness",
                                "/api/recognition/jobs", "/api/completed-studies",
                                "/api/completed-studies/export"})
            if not allowed:
                raise RequestError("Saved-JSON QA permits no image/native/legacy-data operation.", 503)
            if path in {"/api/cases", "/api/jobs"} and self.command != "GET":
                raise RequestError("QA library is read-only.", 405)
            return super().route(path, query, body)

    repo = Path(__file__).resolve().parents[3]
    try:
        with tempfile.TemporaryDirectory(prefix="leaflab-completed-studies-qa-") as directory:
            temporary = Path(directory).resolve()
            store = Store(temporary / "workspace", min_free_bytes=0)
            legacy = repo
            if args.evidence_state != "retained":
                legacy = temporary / "legacy"
                legacy.mkdir(mode=0o700)
                if args.evidence_state == "corrupt":
                    target = legacy / "docs/finishing/2026-10-20/evidence-register.json"
                    target.parent.mkdir(parents=True)
                    target.write_bytes(b'{"schema": "deliberately incomplete QA fixture"}')
            server = make_server(store, legacy, port=args.port)
            server.RequestHandlerClass = SavedOnlyHandler
            server.recognition_service = RecognitionService(backend_status=args.inference_state)
            # Deliberately never call controller.start()/tick(); there is no worker.
            print(json.dumps({"qa_only": True, "worker_started": False,
                "evidence": "retained JSON" if args.evidence_state == "retained" else "temporary unavailable-evidence fixture",
                "inference_state": args.inference_state,
                "evidence_state": args.evidence_state,
                "url": f"http://127.0.0.1:{server.server_port}/"}), flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
    finally:
        builtins.__import__ = original_import


if __name__ == "__main__":
    main()
