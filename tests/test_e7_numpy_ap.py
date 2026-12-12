"""Regression checks for the upstream Ultralytics 8.3.40 AP integrator."""

import ast
from importlib.metadata import PackageNotFoundError, distribution
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from zipfile import ZipFile

import numpy as np

from src.e7_quality_pilot import numpy_ap_compat


def upstream_compute_ap():
    """Use the unmodified upstream function without importing CUDA/vision dependencies."""
    wheel = os.environ.get("E7_ULTRALYTICS_WHEEL")
    member = "ultralytics/utils/metrics.py"
    if wheel:
        with ZipFile(wheel) as archive:
            if "ultralytics-8.3.40.dist-info/METADATA" not in archive.namelist():
                raise ValueError("Expected the Ultralytics 8.3.40 wheel")
            source = archive.read(member).decode()
    else:
        try:
            installed = distribution("ultralytics")
        except PackageNotFoundError as error:
            raise unittest.SkipTest("Ultralytics 8.3.40 wheel or install required for upstream AP check") from error
        if installed.version != "8.3.40":
            raise unittest.SkipTest("Expected installed Ultralytics 8.3.40")
        source = Path(installed.locate_file(member)).read_text(encoding="utf-8")
    function, = (node for node in ast.parse(source).body
                 if isinstance(node, ast.FunctionDef) and node.name == "compute_ap")
    compiled = compile(ast.Module(body=[function], type_ignores=[]), member, "exec")
    namespace = {"np":np}
    exec(compiled, namespace)
    return namespace["compute_ap"]


class PilotNumpyAPTest(unittest.TestCase):
    def test_alias_is_idempotent_and_retains_native_alias(self):
        def native(*args):
            return "native"

        legacy = SimpleNamespace(__version__="legacy", trapz=native, trapezoid=np.trapezoid)
        self.assertEqual(numpy_ap_compat(legacy)["ap_integration"], "native_trapz")
        self.assertIs(legacy.trapz, native)
        modern = SimpleNamespace(__version__="modern", trapezoid=np.trapezoid)
        self.assertEqual(numpy_ap_compat(modern), numpy_ap_compat(modern))
        self.assertIs(modern.trapz, modern.trapezoid)

    def test_ap_equivalence_with_independent_trapezoid_sum(self):
        modern = SimpleNamespace(__version__="modern", trapezoid=np.trapezoid)
        numpy_ap_compat(modern)
        x = np.array([0., .15, .4, .4, 1.])
        curve = np.array([.95, .88, .5, .3, 0.])
        expected = sum((x[i+1]-x[i])*(curve[i+1]+curve[i])/2 for i in range(len(x)-1))
        self.assertAlmostEqual(float(modern.trapz(curve,x)), expected, places=14)

    def test_real_ultralytics_compute_ap(self):
        compute_ap = upstream_compute_ap()
        numpy_ap_compat()
        score, _, _ = compute_ap(np.array([.50,1.0]), np.array([1.,1.]))
        self.assertAlmostEqual(float(score), .995, places=14)
        score, envelope, recall = compute_ap(np.array([.1,.4,.4,.8]), np.array([1.,.7,.6,.2]))
        grid = np.linspace(0,1,101)
        curve = np.interp(grid,recall,envelope)
        expected = sum((a+b)*.005 for a,b in zip(curve[:-1],curve[1:],strict=True))
        self.assertAlmostEqual(float(score), expected, places=14)

    def test_actual_cli_initializes_numpy_in_a_subprocess(self):
        probe = """
import sys
import numpy as np
from src import e7_quality_pilot as pilot
if hasattr(np, 'trapz'):
    del np.trapz
def verify(run):
    assert np.trapz is np.trapezoid
    assert run.name == 'e7-quality-pilot-v1.2'
pilot.package = verify
sys.argv = ['pilot', 'package', '--project', 'unused', '--work', 'unused']
pilot.main()
"""
        subprocess.run([sys.executable,"-c",probe],check=True,capture_output=True)
