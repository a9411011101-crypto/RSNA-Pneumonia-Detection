import json
import unittest
from pathlib import Path
from xml.etree import ElementTree

from results.E6.existing_rescue_complement import coverage, matched


class ComplementTests(unittest.TestCase):
    def test_strict_coverage_and_one_to_one(self):
        target = [0, 0, 10, 10]
        half = [.9, 0, 0, 0, 5, 10]
        full = [.8, 0, *target]
        self.assertEqual(coverage([half], [target], .50), set())
        self.assertEqual(coverage([full], [target, target], .50), {0, 1})
        self.assertEqual(len(matched([(0, full), (1, half)], [target, target], .50)), 1)

    def test_published_figure_counts(self):
        folder = Path(__file__).resolve().parents[1] / "results/E6"
        counts = json.loads((folder / "existing-rescue-complement.json").read_text())["counts"]
        root = ElementTree.parse(folder / "existing-rescue-complement.svg").getroot()
        tag = "{http://www.w3.org/2000/svg}"
        expected = [
            f"{counts[model][prefix + 'gain']} ({counts[model][prefix + 'Small_gain']})"
            for prefix in ("archive_0.50_all_", "archive_0.65_all_")
            for model in ("E2", "E4-H")
        ]
        self.assertEqual([node.text for node in root.findall(tag + "text")], expected)
        self.assertEqual(
            [int(node.attrib["width"]) for node in root.findall(tag + "rect")][1:],
            [10 * int(n.strip("()")) for label in expected for n in label.split()],
        )
