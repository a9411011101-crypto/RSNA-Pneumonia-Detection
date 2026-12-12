"""Observe long commands without changing their arguments, inputs or results."""

import argparse
import codecs
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Event, Thread
from time import perf_counter
from uuid import uuid4


def utc_now():
    return datetime.now(timezone.utc)


def disk_status(path):
    try:
        usage = shutil.disk_usage(path)
        return f"{usage.free / 2**30:.1f} GiB free / {usage.total / 2**30:.1f} GiB total"
    except OSError:
        return "unavailable"


def resources(work, drive=None, *, gpu_enabled=True):
    try:
        import psutil
        ram = f"{psutil.virtual_memory().available / 2**30:.1f} GiB free"
        cpu = f"{psutil.cpu_percent():.0f}%"
    except (ImportError, OSError):
        ram = "unavailable"
        cpu = "unavailable"
    drive_status = f" | Drive {disk_status(drive)}" if drive is not None else ""
    try:
        if not gpu_enabled:
            return f"CPU {cpu} | RAM {ram} | disk {disk_status(work)}{drive_status}"
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"], capture_output=True, text=True,
            timeout=4, check=True,
        )
        gpu = "; ".join(f"GPU {idx}: {util}%  VRAM {used}/{total} MiB"
                        for idx, util, used, total in (line.split(", ") for line in result.stdout.splitlines()))
        gpu = gpu or "GPU unavailable"
    except (OSError, subprocess.SubprocessError, ValueError):
        gpu = "GPU unavailable"
    return f"{gpu} | CPU {cpu} | RAM {ram} | disk {disk_status(work)}{drive_status}"


def worker_resources(pid):
    try:
        import psutil
    except ImportError:
        return "unavailable", "unavailable"
    try:
        worker = psutil.Process(pid)
        memory = f"{worker.memory_info().rss / 2**20:.0f} MiB"
    except (OSError, psutil.Error):
        return "unavailable", "unavailable"
    try:
        traffic = worker.io_counters()
        return memory, f"read {traffic.read_bytes / 2**20:.1f} MiB / wrote {traffic.write_bytes / 2**20:.1f} MiB"
    except (AttributeError, OSError, psutil.Error):
        return memory, "unavailable"


class ProgressState:
    """Measured work for an instrumented worker; excludes verified resume work from the rate."""

    STATES = {"Running", "Verifying", "Saving", "Completed", "Failed", "Resuming", "Warning"}

    def __init__(self, task, total=None, *, verified=0, unit="item"):
        if verified < 0 or (total is not None and not 0 <= verified <= total):
            raise ValueError("Invalid verified work count")
        self.task, self.total, self.unit = task, total, unit
        self.started = perf_counter()
        self.verified = verified
        self.current = (verified, "Resuming" if verified else "Running")

    def update(self, done, status="Running"):
        if status not in self.STATES or done < self.current[0] or (
                self.total is not None and done > self.total):
            raise ValueError("Invalid progress update")
        if status == "Completed" and self.total is not None and done != self.total:
            raise ValueError("Cannot mark unfinished work completed")
        self.current = done, status

    def describe(self):
        done, status = self.current
        elapsed = perf_counter()-self.started
        total = "unknown" if self.total is None else str(self.total)
        remaining = "unknown" if self.total is None else str(self.total-done)
        eta = ""
        if self.total is not None and done > self.verified and done < self.total:
            seconds = elapsed * (self.total-done)/(done-self.verified)
            finish = utc_now()+timedelta(seconds=seconds)
            eta = f" | ETA {seconds:.0f}s | finish {finish.isoformat(timespec='seconds')}"
        return (f"{status} | {self.task} | {done}/{total} {self.unit} | verified on entry {self.verified}"
                f" | remaining {remaining} | elapsed {elapsed:.1f}s"+(eta or " | ETA unknown"))


def checkpoint_status(folder):
    """Display committed epoch markers only; the trainer still verifies their hashes."""
    if folder is None:
        return ""
    try:
        records = [(p.stat().st_mtime, p) for p in folder.glob("epoch-*.json")]
        if records:
            mtime, path = max(records)
            saved = datetime.fromtimestamp(mtime, timezone.utc).isoformat(timespec="seconds")
            epoch = int(path.stem.partition("-")[2])
            return f" | latest checkpoint receipt: epoch {epoch}, saved {saved}; next epoch {epoch + 1}"
    except (OSError, ValueError):
        return " | checkpoint status unavailable"
    return " | no committed epoch receipt"


def run_streamed(command, *, name, log_dir, work, heartbeat_seconds=20, checkpoints=None, cwd=None,
                 progress=None, drive=None, gpu_enabled=True):
    """Stream both child channels and keep one complete log per invocation."""
    if not 10 <= heartbeat_seconds <= 30:
        raise ValueError("Heartbeat interval must be between 10 and 30 seconds")
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"{utc_now():%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}.log"
    stopped = Event()
    start = perf_counter()
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    active = name
    pending = ""

    with log.open("xb") as output, log.with_suffix(".heartbeat.log").open("x", encoding="utf-8") as status:
        def report(message):
            line = f"{utc_now().isoformat(timespec='seconds')} [{name}] {message}"
            print(f"\n{line}", flush=True)
            status.write(line + "\n")
            status.flush()

        def heartbeat():
            while not stopped.wait(heartbeat_seconds):
                try:
                    process = "child process exists" if child.poll() is None else "child process exited"
                    observed = progress.describe() if progress is not None else (
                        f"work progress unknown | elapsed {perf_counter()-start:.1f}s | "
                        "use native worker counters when available")
                    memory, io_status = worker_resources(child.pid)
                    report(f"Heartbeat | monitor alive | {process} | active: {active} | {observed} | "
                           f"worker RSS {memory} | process I/O {io_status} | {resources(work, drive, gpu_enabled=gpu_enabled)}"
                           f"{checkpoint_status(checkpoints)}")
                except OSError as error:
                    print(f"[{name}] Warning | heartbeat report unavailable: {error}", flush=True)

        report(f"Running | log {log}{checkpoint_status(checkpoints)}"
               + (f" | {resources(work, drive, gpu_enabled=gpu_enabled)}" if drive is not None else ""))
        try:
            env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
            child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd, env=env)
        except OSError as error:
            report(f"Failed | could not launch child: {type(error).__name__}: {error}")
            raise
        thread = Thread(target=heartbeat, daemon=True)
        thread.start()
        try:
            with child.stdout:
                for chunk in iter(lambda: child.stdout.read1(4096), b""):
                    output.write(chunk)
                    output.flush()
                    message = decoder.decode(chunk)
                    lines = (pending + message).replace("\r", "\n").split("\n")
                    pending = lines.pop()[-4096:]
                    for line in lines:
                        marker = re.match(r"^\S+ \[(.+?)\] START(?: |$)", line)
                        if marker:
                            active = marker[1]
                    sys.stdout.write(message)
                    sys.stdout.flush()
                sys.stdout.write(decoder.decode(b"", final=True))
                sys.stdout.flush()
            code = child.wait()
        except BaseException:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            report(f"Interrupted or failed while streaming | elapsed {perf_counter()-start:.1f}s | log {log}")
            raise
        finally:
            stopped.set()
            thread.join()
        report(f"{'Completed' if code == 0 else 'Failed'} | exit {code} | "
               f"elapsed {perf_counter()-start:.1f}s{checkpoint_status(checkpoints)}")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--log-dir", required=True, type=Path)
    parser.add_argument("--work", default=Path.cwd(), type=Path)
    parser.add_argument("--drive", type=Path, help="Report filesystem capacity for a mounted Drive path")
    parser.add_argument("--checkpoints", type=Path)
    parser.add_argument("--cpu-only", action="store_true")
    parser.add_argument("--heartbeat-seconds", type=int, default=20)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("Provide a child command after --")
    raise SystemExit(run_streamed(command, name=args.stage, log_dir=args.log_dir,
                                  work=args.work, checkpoints=args.checkpoints, drive=args.drive,
                                  heartbeat_seconds=args.heartbeat_seconds, gpu_enabled=not args.cpu_only))


if __name__ == "__main__":
    main()
