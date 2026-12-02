"""Small POSIX lifecycle guards. No inference, journal recovery or budget changes."""
from contextlib import contextmanager
import fcntl
import os
import signal
import stat


@contextmanager
def resume_owner_lock(workspace, resume):
    """Hold the immutable session inode for this service's whole lifetime."""
    if not resume:
        # Fresh Workshop creates its private directory exclusively.
        yield
        return
    directory = workspace.lstat()
    if not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid() or directory.st_mode & 0o077:
        raise ValueError('Private current-owned workspace required')
    descriptor = os.open(workspace / 'session.json', os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError('Private current-owned session required')
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError('This workshop already has a live owner; no new startup') from error
        yield
    finally:
        os.close(descriptor)


@contextmanager
def graceful_termination(*, defer_initial=False):
    """Route launchd's normal stop through the same close path as Ctrl-C."""
    previous = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    class Termination:
        enabled = not defer_initial
        requested = False
        raised = False
        def activate(self):
            self.enabled = True
            if self.requested:
                interrupt(None, None)
        def defer(self):
            self.enabled = False
    termination = Termination()
    def interrupt(signum, frame):
        termination.requested = True
        if termination.enabled and not termination.raised:
            termination.raised = True
            raise KeyboardInterrupt
    for sig in previous:
        signal.signal(sig, interrupt)
    try:
        yield termination
    finally:
        for sig, old in previous.items():
            signal.signal(sig, old)
