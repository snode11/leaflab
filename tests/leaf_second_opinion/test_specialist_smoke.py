"""Generated-only watchdog tests. No retained assets or specialist loads."""
import importlib
from types import SimpleNamespace

import pytest

from experiments.leaf_second_opinion.contracts import CollectionError


def module():
    name = "scripts.second_opinion_specialist_smoke"
    assert importlib.util.find_spec(name) is not None, "smoke implementation missing"
    return importlib.import_module(name)


class FakeClock:
    def __init__(self):
        self.now = 0.

    def __call__(self):
        return self.now


class FakeProcess:
    pid = 123456
    exitcode = 0

    def __init__(self, **kwargs):
        self.alive = False

    def start(self):
        self.alive = True

    def is_alive(self):
        return self.alive

    def join(self, timeout=0):
        self.alive = False

    def close(self):
        pass

    def kill(self):
        self.alive = False


class FakePipe:
    def __init__(self, clock, mode):
        self.clock, self.mode, self.queue, self.sent = clock, mode, [], []

    def send(self, value):
        self.sent.append(value)
        if value == "load" and self.mode != "load_timeout":
            self.queue.append(("loaded", dict(seconds=.1, python="fake", torch="fake", device="cpu", dtype="float32", threads=2)))
        elif value == "predict" and self.mode not in ("predict_timeout", "worker_exit"):
            self.queue.append(("result", dict(seconds=.2, probabilities=[.2,.6,.2], predicted_label="late_blight")))
        elif value == "close":
            self.queue.append(("closed", {}))

    def poll(self, timeout=0):
        self.clock.now += timeout
        return bool(self.queue)

    def recv(self):
        return self.queue.pop(0)

    def close(self):
        pass


def harness(monkeypatch, mode="success"):
    api = module()
    clock = FakeClock()
    pipe = FakePipe(clock, mode)
    child = FakePipe(clock, mode)
    process = FakeProcess()
    if mode == "worker_exit":
        process.is_alive = lambda: "predict" not in pipe.sent
    context = SimpleNamespace(Pipe=lambda: (pipe,child), Process=lambda **kwargs:process)
    monkeypatch.setattr(api.time, "monotonic", clock)
    monkeypatch.setattr(api.multiprocessing, "get_context", lambda _: context)

    class Monitor:
        peak_child = 0
        peak_parent = 0

        def sample(self, process):
            self.peak_child = 5*2**30 if mode == "rss" else 1024
            self.peak_parent = 2*2**30 if mode == "parent_rss" else 1024
            if mode in ("rss", "parent_rss"):
                raise CollectionError("RSS limit")

        def cleanup(self, process, *, normal):
            process.alive = False
            return dict(ok=mode != "cleanup_failure", seconds=.01, remaining=0 if mode != "cleanup_failure" else 1)

    return api, clock, pipe, Monitor()


@pytest.mark.parametrize("mode", ["success","load_timeout","predict_timeout","worker_exit","rss","parent_rss","cleanup_failure","cancel"])
def test_serial_attempt_watchdog_stops_and_cleans_without_retry(monkeypatch, mode):
    api, clock, pipe, monitor = harness(monkeypatch, mode)
    result = api._run_one("compact",0,{},b"generated",monitor,deadline=1800,
                          cancel=lambda: mode == "cancel")
    assert result["complete"] is (mode == "success")
    assert result["load_attempts"] <= 1 and result["predict_attempts"] <= 1
    assert pipe.sent.count("load") <= 1 and pipe.sent.count("predict") <= 1
    assert result["cleanup"]["ok"] is (mode != "cleanup_failure")
    if mode == "load_timeout":
        assert result["predict_attempts"] == 0 and 180 <= clock.now < 181
    if mode == "predict_timeout":
        assert 60 <= clock.now < 61


def test_cumulative_deadline_takes_precedence(monkeypatch):
    api, clock, _, monitor = harness(monkeypatch,"load_timeout")
    result = api._run_one("dino",1,{},b"generated",monitor,deadline=.25,cancel=lambda:False)
    assert not result["complete"] and .25 <= clock.now < .4


@pytest.mark.parametrize("fail_at", [None,0,2,5])
def test_six_fixed_serial_sessions_and_bounded_durable_partial_report(tmp_path, monkeypatch, fail_at):
    api = module()
    calls = []
    assets = dict(metadata_admission=SimpleNamespace(admission_sha256="a"*64,fold_states=()),
                  local_admission_sha256="b"*64,plan={"original_admission_sha256":"c"*64})
    monkeypatch.setattr(api, "_admitted", lambda *_: assets)
    monkeypatch.setattr(api, "_Monitor", lambda: SimpleNamespace(preflight=lambda:None))
    def fake_run(model,fold,assets,image,monitor,*,deadline,cancel):
        assert image.startswith(b"\xff\xd8")
        calls.append((model,fold))
        return dict(model=model,fold=fold,complete=len(calls)-1 != fail_at,load_attempts=1,predict_attempts=1,
                    cleanup={"ok":True})
    monkeypatch.setattr(api,"_run_one",fake_run)
    out = tmp_path/"report.jsonl"
    result = api.run_smoke(tmp_path,tmp_path,out)
    expected = [(m,f) for m in ("compact","dino") for f in range(3)]
    assert calls == expected[:6 if fail_at is None else fail_at+1]
    assert result["complete"] is (fail_at is None)
    assert out.stat().st_size <= 2**20
    assert result["generated_input_sha256"]
    before = out.read_bytes()
    with pytest.raises(CollectionError):
        api.run_smoke(tmp_path,tmp_path,out)
    assert out.read_bytes() == before


def test_generated_input_is_deterministic_448_rgb():
    api = module()
    from PIL import Image
    import io
    assert api._generated_image() == api._generated_image()
    with Image.open(io.BytesIO(api._generated_image())) as image:
        assert image.size == (448,448) and image.mode == "RGB"


def test_cleanup_terminates_kills_and_reaps_only_observed_owned_tree(monkeypatch):
    api = module()
    calls = []
    class Owned:
        pid = 246810
        def is_running(self): return True
        def terminate(self): calls.append("terminate")
        def kill(self): calls.append("kill")
    owned = Owned()
    monitor = api._Monitor()
    monitor.owned = {(owned.pid,1.):owned}
    def wait_procs(procs,timeout):
        calls.append("wait")
        return ([],procs) if "kill" not in calls else (procs,[])
    monkeypatch.setattr(monitor.psutil,"wait_procs",wait_procs)
    process = FakeProcess()
    process.alive = True
    result = monitor.cleanup(process,normal=False)
    assert result["ok"] is True
    assert calls == ["terminate","wait","kill","wait"]


def test_missing_supervision_fails_before_admission_or_child(tmp_path, monkeypatch):
    api = module()
    def refuse(): raise CollectionError("supervision unavailable")
    monkeypatch.setattr(api,"_Monitor",refuse)
    monkeypatch.setattr(api,"_admitted",lambda *_:pytest.fail("admission should not start"))
    with pytest.raises(CollectionError):
        api.run_smoke(tmp_path,tmp_path,tmp_path/"report")
    assert not (tmp_path/"report").exists()


def test_owned_sleep_process_is_reaped_by_multiprocessing_not_psutil():
    api = module()
    import multiprocessing
    import time
    process = multiprocessing.get_context("spawn").Process(target=time.sleep,args=(30,))
    monitor = api._Monitor()
    process.start()
    try:
        monitor.sample(process)
        result = monitor.cleanup(process,normal=False)
        assert result["ok"] is True
        assert result["seconds"] <= 5 and not process.is_alive()
        assert process.exitcode is not None
    finally:
        if process.is_alive():
            process.kill()
        process.join(timeout=2)
        if not process.is_alive():
            process.close()


def _generated_worker(pipe,*args):
    assert pipe.recv() == "load"
    pipe.send(("loaded",dict(seconds=.01,python="fake",torch="fake",device="cpu",dtype="float32",threads=2)))
    assert pipe.recv() == "predict"
    pipe.send(("result",dict(seconds=.01,probabilities=[.2,.6,.2],predicted_label="late_blight")))
    assert pipe.recv() == "close"
    pipe.send(("closed",{}))
    pipe.close()


def test_spawned_fake_session_has_one_dispatch_each_and_clean_exit(monkeypatch):
    api = module()
    import time
    monkeypatch.setattr(api,"_child",_generated_worker)
    record = api._run_one("compact",0,{},b"generated",api._Monitor(),deadline=time.monotonic()+10,cancel=lambda:False)
    assert record["complete"] is True
    assert record["load_attempts"] == record["predict_attempts"] == 1
    assert record["cleanup"]["ok"] is True
    assert record["peak_child_rss_bytes"] > 0


@pytest.mark.parametrize("failure", ["inspect", "terminate", "wait", "kill"])
def test_control_errors_never_skip_direct_or_other_owned_cleanup(monkeypatch,failure):
    api = module()
    clock, calls = FakeClock(), []
    monitor = api._Monitor()
    monkeypatch.setattr(api.time,"monotonic",clock)
    class Owned:
        def __init__(self,pid): self.pid = pid
        def is_running(self):
            calls.append((self.pid,"inspect"))
            if self.pid == 1 and failure == "inspect": raise PermissionError("inspection")
            return True
        def terminate(self):
            calls.append((self.pid,"terminate"))
            if self.pid == 1 and failure == "terminate": raise PermissionError("termination")
        def kill(self):
            calls.append((self.pid,"kill"))
            if self.pid == 1 and failure == "kill": raise PermissionError("kill")
    one,two = Owned(1),Owned(2)
    monitor.owned = {(1,10.):one,(2,20.):two}
    class Direct(FakeProcess):
        def join(self,timeout=0):
            calls.append(("direct","join",timeout))
            assert 0 <= timeout <= 5-clock.now
            clock.now += min(timeout,.1)
        def kill(self):
            calls.append(("direct","kill"))
            self.alive = False
    direct = Direct(); direct.alive = True
    def wait(procs,timeout):
        calls.append(("wait",tuple(p.pid for p in procs),timeout))
        assert direct.pid not in [p.pid for p in procs]
        assert 0 <= timeout <= 5-clock.now
        clock.now += min(timeout,.1)
        if failure == "wait": raise PermissionError("wait")
        return [],procs
    monkeypatch.setattr(monitor.psutil,"wait_procs",wait)
    result = monitor.cleanup(direct,normal=False)
    assert ("direct","kill") in calls
    assert any(c[:2] == ("direct","join") for c in calls)
    assert (2,"terminate") in calls and (2,"kill") in calls
    assert result["ok"] is False and result["seconds"] <= 5
    assert result["unknown"] is True
    assert result["remaining"] is None  # never manufacture a verified zero
    assert not direct.alive


def test_cleanup_error_is_sticky_even_when_later_wait_observes_no_survivors(monkeypatch):
    api = module()
    monitor = api._Monitor()
    class Owned:
        pid = 10
        def is_running(self): return True
        def terminate(self): raise PermissionError("terminate")
        def kill(self): pass
    monitor.owned = {(10,1.):Owned()}
    monkeypatch.setattr(monitor.psutil,"wait_procs",lambda procs,timeout:(procs,[]))
    direct = FakeProcess(); direct.alive = True
    result = monitor.cleanup(direct,normal=False)
    assert result["ok"] is False
    assert result["unknown"] is True and result["remaining"] is None


def test_cleanup_failure_stops_before_next_model_session(tmp_path,monkeypatch):
    api, _, _, monitor = harness(monkeypatch,"cleanup_failure")
    monitor.preflight = lambda:None
    assets = dict(metadata_admission=SimpleNamespace(admission_sha256="a"*64,fold_states=()),
                  local_admission_sha256="b"*64,plan={"original_admission_sha256":"c"*64})
    monkeypatch.setattr(api,"_admitted",lambda *_:assets)
    monkeypatch.setattr(api,"_Monitor",lambda:monitor)
    result = api.run_smoke(tmp_path,tmp_path,tmp_path/"report.jsonl")
    assert result["complete"] is False and len(result["attempts"]) == 1
    assert result["attempts"][0]["cleanup"]["ok"] is False


def test_cleanup_waits_share_deadline_and_leave_direct_reap_time(monkeypatch):
    api = module()
    clock, calls = FakeClock(), []
    monitor = api._Monitor()
    monkeypatch.setattr(api.time,"monotonic",clock)
    class Owned:
        pid = 12
        def is_running(self): return True
        def terminate(self): pass
        def kill(self): pass
    monitor.owned = {(12,1.):Owned()}
    def wait(procs,timeout):
        clock.now += timeout
        calls.append(("wait",clock.now))
        return [],procs
    monkeypatch.setattr(monitor.psutil,"wait_procs",wait)
    class Direct(FakeProcess):
        def kill(self):
            calls.append(("kill",clock.now))
            self.alive = False
        def join(self,timeout=0):
            clock.now += timeout
            calls.append(("join",clock.now))
    direct = Direct(); direct.alive = True
    result = monitor.cleanup(direct,normal=False)
    assert calls == [("wait",1.),("wait",4.),("kill",4.),("join",5.)]
    assert result["seconds"] == 5 and result["ok"] is False
    assert result["remaining"] == 1 and result["unknown"] is False


def test_reused_or_gone_owned_identity_is_not_signalled(monkeypatch):
    api = module()
    monitor = api._Monitor()
    class Reused:
        pid = 42
        def is_running(self): return False
        def terminate(self): pytest.fail("must not signal replaced identity")
        def kill(self): pytest.fail("must not signal replaced identity")
    monitor.owned = {(42,1.):Reused()}
    monkeypatch.setattr(monitor.psutil,"wait_procs",lambda procs,timeout:([],[]))
    result = monitor.cleanup(FakeProcess(),normal=False)
    assert result["ok"] is True and result["remaining"] == 0 and not result["unknown"]
