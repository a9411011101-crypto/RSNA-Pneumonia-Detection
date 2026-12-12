"""Colab console watchdog with separate resource sampling and Drive mirroring."""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from threading import Event, Thread
from time import monotonic
from uuid import uuid4

from src.dataset import atomic_output
from src.execution_monitor import resources, utc_now, worker_resources


def run(command, local, drive, name, *, gpu=False, interval=10, idle_limit=1800):
    start = last_output = monotonic()
    stop = Event()
    sample = "resource sample pending"
    last_phase = name
    timed_out = False
    print(f"{utc_now().isoformat()} [{name}] Running | starting local monitor", flush=True)
    local.mkdir(parents=True, exist_ok=True)
    log = local / f"{name}-{uuid4().hex}.log"
    child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env={**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"})

    def measure():
        nonlocal sample
        while not stop.is_set():
            rss, traffic = worker_resources(child.pid)
            sample = f"{resources(local, gpu_enabled=gpu)} | worker RSS {rss} | I/O {traffic}"
            stop.wait(interval)

    def heartbeat():
        nonlocal timed_out
        while not stop.wait(interval):
            quiet = monotonic() - last_output
            print(f"[{name}] Heartbeat | {last_phase} | elapsed {monotonic()-start:.1f}s | "
                  f"last worker output {quiet:.1f}s ago | {sample}", flush=True)
            if quiet >= idle_limit and child.poll() is None:
                timed_out = True
                child.kill()

    def mirror():
        while True:
            try:
                with atomic_output(drive / log.name) as pending:
                    shutil.copyfile(log, pending)
            except OSError as error:
                print(f"[{name}] log sync pending: {error}", flush=True)
            if stop.wait(20):
                try:
                    with atomic_output(drive / log.name) as pending:
                        shutil.copyfile(log, pending)
                except OSError as error:
                    print(f"[{name}] final log sync failed: {error}", flush=True)
                return

    pending_line = ""
    from codecs import getincrementaldecoder
    decoder = getincrementaldecoder("utf-8")(errors="replace")
    with log.open("xb") as stream, child.stdout:
        print(f"[{name}] Heartbeat | local monitor started | worker progress pending", flush=True)
        for target in (measure, heartbeat, mirror):
            thread = Thread(target=target, daemon=True)
            thread.start()
        mirror_thread = thread
        try:
            for raw in iter(lambda: child.stdout.read1(4096), b""):
                last_output = monotonic()
                message = decoder.decode(raw)
                lines = (pending_line + message).replace("\r", "\n").split("\n")
                pending_line = lines.pop()[-4096:]
                for line in lines:
                    if "] START" in line:
                        last_phase = line
                print(message, end="", flush=True)
                stream.write(raw)
                stream.flush()
            code = child.wait()
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            stop.set()
    mirror_thread.join(timeout=2)
    if mirror_thread.is_alive():
        print(f"[{name}] Drive log sync timed out; local log: {log}", flush=True)
    if timed_out:
        print(f"[{name}] Failed | worker output idle timeout", flush=True)
    print(f"[{name}] {'Completed' if code == 0 else 'Failed'} | exit {code}", flush=True)
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, required=True)
    parser.add_argument("--drive", type=Path, required=True)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--gpu", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    raise SystemExit(run(args.command[1:], args.local, args.drive, args.stage, gpu=args.gpu))
