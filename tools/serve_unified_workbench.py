"""Compose pinned source + canonical assets + Contact; no copies or native owner.

prepare writes one small manifest. serve is an explicit read-only preview using
the existing authenticated Handler and saved-study GETs, never a native restart.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from leaflab.app import presenter_assets as assets
from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes


def prepare_workbench(presenter_root, source_root, contact_root, output):
    roots = [Path(value) for value in (presenter_root, source_root, contact_root)]
    for root in roots:
        if not root.is_absolute() or not root.is_dir() or root.resolve(strict=True) != root:
            raise ValueError("Canonical nonsymlink composition roots are required")
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError("Never overwrite an existing composition")
    if (not output.is_absolute() or ".." in output.parts or output.parent.resolve(strict=True) != output.parent
            or any(output.is_relative_to(root) for root in roots)):
        raise ValueError("Composition metadata must be outside the original roots")
    assets._rows(roots[0])  # Metadata only: do not read/copy canonical assets.
    pins = [hashlib.sha256(read_bytes(root / name, assets.MAX_MANIFEST)).hexdigest()
            for root, name in ((roots[0], "PRESENTER_ASSETS.json"), (roots[2], "static-manifest.json"))]
    rows = []
    try:
        for parent, directories, files in os.walk(roots[1], followlinks=False):
            directories[:] = sorted(d for d in directories if not d.startswith(".")
                                    and d not in {"tests", "node_modules", "assets", "data"})
            if any((Path(parent) / d).is_symlink() for d in directories):
                raise ValueError("Authored source directories must not be symbolic links")
            for name in sorted(files):
                path = Path(parent) / name
                if path.suffix.lower() not in assets.CODE_SUFFIXES or name.startswith("."):
                    continue
                relative = assets._name(path.relative_to(roots[1]).as_posix())
                raw = read_bytes(path, assets.MAX_SOURCE_BYTES)
                rows.append(dict(path="demo/" + relative, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                                 mime=assets.TYPES[path.suffix.lower()][0]))
    except StorageError as error:
        raise ValueError("An authored source file is unsafe") from error
    value = dict(schema="leaflab_unified_workbench_v1", presenter_root=str(roots[0]),
                 presenter_manifest_sha256=pins[0], source_root=str(roots[1]), source_files=rows,
                 source_bytes=sum(row["bytes"] for row in rows), contact_root=str(roots[2]),
                 contact_manifest_sha256=pins[1], native_commands=False)
    if (not {"demo/index.html", "demo/app.js"} <= {r["path"] for r in rows}
            or len(rows) > 64 or value["source_bytes"] > assets.MAX_SOURCE_BYTES):
        raise ValueError("The authored overlay must be bounded and include its entry/app")
    raw = (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 64 * 1024:
        raise ValueError("Composition metadata exceeds64KiB")
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return assets.read_workbench_manifest(output)


def make_preview_server(manifest, workspace, legacy_root, *, port=0):
    config = assets.read_workbench_manifest(manifest)
    workspace = Path(workspace)
    if workspace.exists() or workspace.is_symlink():
        raise FileExistsError("Use a fresh read-only preview workspace; never reopen a native owner")
    from leaflab.app import server as app
    from leaflab.demo.assets import model_identity
    from leaflab.storage import Store
    if app.CONTACT_ROOT != Path(config["contact_root"]):
        raise ValueError("Set LEAFLAB_CONTACT_BUILD_ROOT before importing the application server")
    reason = "Read-only unified preview; the original native owner and command allowance are not replaced."

    class ReadOnlyHandler(app.Handler):
        def send(self, status, data, content_type="application/json", extra=None):
            self._workbench_embed_response = False
            if status == 200 and self.command == "GET":
                path = urlsplit(self.path).path
                if path in app.ENTRY_PATHS or path.startswith("/contact/"):
                    try:
                        current = assets.read_workbench_manifest(manifest)
                        assets.require(current == config and app.CONTACT_ROOT == Path(config["contact_root"]))
                    except assets.PresenterAssetError:
                        # Contact's own manifest may be internally consistent
                        # but no longer be the composition frozen at startup.
                        # Refuse before sending headers/bytes, without a cookie
                        # or fallback to a different build.
                        return super().send(503, {"error": "The frozen Contact build changed or is unavailable. No replacement build was served."})
            if status == 200 and self.command == "GET" and content_type == "text/html; charset=utf-8":
                parsed = urlsplit(self.path)
                origin = "http://127.0.0.1:" + str(self.server.server_port)
                self._workbench_embed_response = (parsed.path in ("/contact/", "/contact/index.html")
                    and parsed.query == "workbench=1" and self.headers.get_all("Origin") in (None, [origin]))
            try:
                super().send(status, data, content_type, extra)
            finally:
                self._workbench_embed_response = False

        def send_header(self, name, value):
            if name.lower() == "content-security-policy" and getattr(self, "_workbench_embed_response", False):
                value = value.replace("frame-ancestors 'none'", "frame-ancestors 'self'")
            super().send_header(name, value)

        def dispatch(self, write):
            # The original backup-import write is dispatched before route().
            # Seal writes here as well; retain the original session handshake.
            if not write or (self.command == "POST" and urlsplit(self.path).path == "/api/session"):
                return super().dispatch(write)
            self.close_connection = True
            try:
                self.boundary(True)
                self.authenticated()
                status = 503 if urlsplit(self.path).path.startswith("/api/demo/") else 405
                raise app.RequestError(reason if status == 503 else "This unified preview is read-only.", status)
            except app.RequestError as error:
                self.send(error.status, {"error": str(error)})

        def route(self, path, query, body):
            expected = "http://127.0.0.1:" + str(self.server.server_port)
            if self.headers.get_all("Origin") not in (None, [expected]):
                raise app.RequestError("Same-origin request required.", 403)
            saved_demo = (path == "/api/demo/cases"
                          or path.startswith(("/api/demo/cases/", "/api/demo/field-guide/")))
            # Do not let an unknown native GET instantiate an inherited service.
            # Only the explicit saved readers cross this read-only boundary.
            native = ((path.startswith("/api/demo/") and not saved_demo)
                      or (path.startswith("/api/recognition/") and path != "/api/recognition/comparison"))
            if native:
                if query or body is not None:
                    raise app.RequestError(reason, 503)
                if path == "/api/demo/readiness":
                    tasks = [dict(task_id=task, display_name=task.title(), ready=False, status="unavailable",
                                  reason=reason, model_id=model_identity(task)["id"], class_count=count)
                             for task, count in (("tomato", 3), ("flowers", 102))]
                    self.send(200, dict(schema="leaflab_demo_readiness_v1", default_task_id="tomato", tasks=tasks))
                    return
                if path == "/api/demo/flower-guides/readiness":
                    self.send(200, dict(schema="leaflab_flower_guide_readiness_v1", ready=False, reason=reason,
                                        models={arm: model_identity("flowers", flower_arm=arm) for arm in ("A", "B")}))
                    return
                raise app.RequestError(reason, 503)
            saved_demo = (path == "/api/demo/cases" or path.startswith("/api/demo/cases/")
                          or path == "/api/demo/field-guide/catalog"
                          or path.startswith("/api/demo/field-guide/images/"))
            if ((path.startswith("/api/demo/") and not saved_demo)
                    or (path.startswith("/api/recognition/") and path != "/api/recognition/comparison")):
                # Unknown native GETs must not construct a replacement service
                # before the inherited router gets a chance to reject them.
                raise app.RequestError(reason, 503)
            if self.command != "GET":
                raise app.RequestError("This unified preview is read-only.", 405)
            if path.endswith("/readiness"):
                raise app.RequestError(reason, 503)
            if path == "/api/health":
                self.send(200, dict(storage=self.server.store.health(), app_version="1.0.0", controller_error=None,
                    model_worker_busy=False, running_jobs=[], models={name: dict(ready=False, status="unavailable", reason=reason)
                    for name in ("compact", "dino")}))
                return
            super().route(path, query, body)  # Existing authenticated saved-study GETs.

    server = app.make_server(Store(workspace), legacy_root, port=port)
    server.RequestHandlerClass = ReadOnlyHandler
    # Deliberately do not start the inference controller or instantiate DemoRecognitionService.
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    for name in ("presenter-root", "source-root", "contact-root", "output"):
        prepare.add_argument("--" + name, type=Path, required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--manifest", type=Path, required=True)
    serve.add_argument("--workspace", type=Path, required=True)
    serve.add_argument("--legacy-root", type=Path, required=True)
    serve.add_argument("--port", type=int, default=0)
    args = parser.parse_args(argv)
    if args.command == "prepare":
        config = prepare_workbench(args.presenter_root, args.source_root, args.contact_root, args.output)
        print(json.dumps(dict(manifest=str(args.output), source_files=len(config["source_files"]),
                              source_bytes=config["source_bytes"], native_commands=False)))
        return
    config = assets.read_workbench_manifest(args.manifest)
    os.environ.update(LEAFLAB_PRESENTER_ROOT=config["presenter_root"],
                      LEAFLAB_CONTACT_BUILD_ROOT=config["contact_root"], LEAFLAB_WORKBENCH_MANIFEST=str(args.manifest))
    server = make_preview_server(args.manifest, args.workspace, args.legacy_root, port=args.port)
    print(f"http://127.0.0.1:{server.server_port}/presenter/ (read-only; native allowance unchanged)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
