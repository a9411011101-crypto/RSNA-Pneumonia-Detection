"""Flushed console events and a low-volume, per-invocation Drive journal."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

_journal = ContextVar("e1_progress_journal", default=None)


def event(message):
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    line = f"{stamp} {message}"
    print(line, flush=True)
    journal = _journal.get()
    if journal is None or journal["failed"]:
        return
    try:
        with journal["path"].open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")
    except OSError as error:
        journal["failed"] = True
        print(f"[Journal] Drive log unavailable: {error}. Console logging continues.", flush=True)


@contextmanager
def run_log(directory):
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = directory / f"{now}-{uuid4().hex[:8]}.log"
    journal = {"path": path, "failed": False}
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        journal["failed"] = True
        print(f"[Journal] Cannot create {directory}: {error}", flush=True)
    token = _journal.set(journal)
    try:
        if not journal["failed"]:
            event(f"[Journal] {path}")
        yield
    finally:
        _journal.reset(token)


@contextmanager
def stage(name, detail=""):
    suffix = f" | {detail}" if detail else ""
    started = perf_counter()
    event(f"[{name}] START{suffix}")
    try:
        yield
    except BaseException as error:
        event(f"[{name}] FAILED after {perf_counter()-started:.2f}s{suffix} | {type(error).__name__}: {error}")
        raise
    else:
        event(f"[{name}] OK in {perf_counter()-started:.2f}s{suffix}")


@contextmanager
def work_progress(name, total, *, unit="batch", enabled=True):
    """Count completed work. Batch updates stay in the console, outside the journal."""
    if not enabled:
        yield lambda **metrics: None
        return
    from tqdm.auto import tqdm

    with tqdm(total=total, desc=name, unit=unit, mininterval=1.0) as bar:
        def advance(**metrics):
            bar.set_postfix(metrics, refresh=False)
            bar.update()

        yield advance


def remaining_time(seconds, remaining):
    """Estimate time to the configured upper bound from completed units."""
    return sum(seconds) / len(seconds) * remaining if seconds else None
