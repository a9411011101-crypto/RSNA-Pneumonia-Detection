"""Smoke-test a packaged external tool in a fresh directory without the checkout."""
import argparse
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(zip_path, dependencies):
    notebook = Path("notebooks/RSNA_E6_External_Execution.ipynb")
    cells = json.loads(notebook.read_bytes())["cells"]
    for cell in cells:
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), str(notebook), "exec")
    tree = ast.parse("".join(cells[1]["source"]))
    scope = {}
    for node in tree.body:
        standard_import = isinstance(node, (ast.Import, ast.ImportFrom)) and "google.colab" not in ast.unparse(node)
        constant = isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) in {"commit", "expected_sha"}
        if standard_import or constant or isinstance(node, ast.FunctionDef):
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(notebook), "exec"), scope)
    raw = zip_path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        repo = scope["verify_extract"](raw, folder)
        try:
            scope["verify_extract"](raw+b"x", folder)
        except ValueError:
            pass
        else:
            raise AssertionError("Tampered ZIP was accepted")
        env = {k:v for k,v in os.environ.items() if k not in {"PYTHONPATH","PYTHONHOME"}}
        if dependencies:
            env["PYTHONPATH"] = str(dependencies.resolve())
        for module in ("results.E6.export_p1","results.E6.archive_e1_flip","src.execution_monitor"):
            subprocess.run([sys.executable,"-m",module,"--help"],env=env,cwd=repo,check=True,stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable,"-c","from results.E7.round2.soft_nms_dual import frozen; frozen()"],
                       env=env,cwd=repo,check=True)
    print("Isolated bootstrap, three CLI imports, A/B Freeze, tamper rejection: PASS")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    parser.add_argument("--dependencies",type=Path)
    args=parser.parse_args()
    verify(args.zip,args.dependencies)
