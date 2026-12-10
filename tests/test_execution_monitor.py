import contextlib
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from src.execution_monitor import ProgressState, checkpoint_status, disk_status, run_streamed


class ExecutionMonitorTest(unittest.TestCase):
    def test_interruption_keeps_flushed_work_and_status(self):
        class InterruptOnce(io.StringIO):
            def write(self, value):
                if value.strip() == "before interruption":
                    raise KeyboardInterrupt
                return super().write(value)

        with TemporaryDirectory() as temp:
            work = Path(temp)
            with contextlib.redirect_stdout(InterruptOnce()), self.assertRaises(KeyboardInterrupt):
                run_streamed([sys.executable, "-c", "import time; print('before interruption'); time.sleep(60)"],
                             name="interrupt-test", log_dir=work, work=work, gpu_enabled=False)
            status, = work.glob("*.heartbeat.log")
            raw, = (p for p in work.glob("*.log") if p != status)
            self.assertIn(b"before interruption", raw.read_bytes())
            self.assertIn("Interrupted or failed", status.read_text())

    def test_streams_original_error_and_preserves_nonzero_exit(self):
        with TemporaryDirectory() as temp:
            work = Path(temp)
            console = io.StringIO()
            with contextlib.redirect_stdout(console):
                code = run_streamed(
                    [sys.executable, "-u", "-c",
                     "import sys; print('progress 1/2'); print('specific error', file=sys.stderr); sys.exit(7)"],
                    name="probe", log_dir=work, work=work,
                )
            self.assertEqual(code, 7)
            text = console.getvalue()
            self.assertLess(text.index("specific error"), text.index("Failed | exit 7"))
            log, = [p for p in work.glob("*.log") if ".heartbeat." not in p.name]
            self.assertIn(b"progress 1/2", log.read_bytes())
            self.assertIn(b"specific error", log.read_bytes())

    def test_only_checkpoint_receipt_counts_for_display(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "epoch-01.pt").touch()
            self.assertIn("no committed", checkpoint_status(folder))
            (folder / "epoch-01.json").touch()
            self.assertIn("next epoch 2", checkpoint_status(folder))

    def test_rejects_unbounded_heartbeat_interval(self):
        with TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "between 10 and 30"):
                run_streamed([], name="probe", log_dir=temp, work=temp, heartbeat_seconds=60)

    def test_resume_uses_verified_count_and_does_not_fake_eta(self):
        state = ProgressState("infer",50,verified=40,unit="image")
        self.assertIn("Resuming",state.describe())
        self.assertIn("ETA unknown",state.describe())
        state.update(42,"Verifying")
        self.assertIn("42/50",state.describe())
        self.assertIn("finish",state.describe())
        with self.assertRaises(ValueError):
            state.update(43,"Completed")

    def test_monitor_reports_drive_separately_and_allows_unavailable_mount(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp)
            console=io.StringIO()
            with contextlib.redirect_stdout(console):
                code=run_streamed([sys.executable,"-u","-c","print('ok')"],name="drive-test",
                                  log_dir=folder,work=folder,drive=folder/"mount-missing")
            self.assertEqual(code,0)
            self.assertIn("GiB free",disk_status(folder))
            self.assertIn("Drive unavailable",console.getvalue())
            self.assertIn("Completed | exit 0",console.getvalue())
