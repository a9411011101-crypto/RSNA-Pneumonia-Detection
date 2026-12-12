import tempfile
import unittest
from pathlib import Path

from results.E6.archive_e1_flip import flipped_xywh1024, validate_flip_rows
from src.e6_tta import inverse, match
from src.leaderboard_batch import batches


def rows(ids):
    return [{"patientId":pid,"frame_size":[512,512],"source_png_size":[512,512],
             "boxes":[[.2,400,20,450,60]]} for pid in ids]


class FlipBatchRoundtripTest(unittest.TestCase):
    def test_interrupt_resume_manifest_and_adapter(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            settings={"batch":2,"model":"E1","row_schema":"e1-flip-xyxy512-v2"}
            ids=["a","b","c"]
            validate=lambda data,keys: validate_flip_rows(data,keys,"calibration")

            def interrupted(keys):
                if keys==["c"]:
                    raise RuntimeError("synthetic interruption")
                return rows(keys)

            with self.assertRaisesRegex(RuntimeError,"synthetic"):
                batches(path,settings,ids,interrupted,validator=validate)
            first=path/"batch-00000.json"
            saved=first.read_bytes()
            self.assertFalse((path/"manifest.json").exists())
            called=[]
            def remaining(keys):
                called.append(keys)
                return rows(keys)
            result=batches(path,settings,ids,remaining,validator=validate)
            self.assertEqual(called,[["c"]])
            self.assertEqual(first.read_bytes(),saved)
            self.assertEqual(batches(path,settings,ids,validator=validate),result)
            flipped = flipped_xywh1024(result[0])
            self.assertEqual(inverse(flipped[0]),[.2,0,124,40,100,80])
            self.assertTrue(match([inverse(flipped[0])],flipped)[0]["paired"])
            first.write_bytes(saved+b" ")
            with self.assertRaisesRegex(ValueError,"verification"):
                batches(path,settings,ids,validator=validate)

    def test_invalid_rows_rejected_before_write_and_native_size(self):
        row=rows(["a"])[0]
        row["size"]=[1024,768]
        del row["source_png_size"]
        validate_flip_rows([row],["a"],"test")
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            with self.assertRaisesRegex(ValueError,"schema"):
                batches(path,{"batch":16,"model":"E1"},["a"],lambda _: [row],
                        validator=lambda data,ids:validate_flip_rows(data,ids,"held_out"))
            self.assertEqual(list(path.iterdir()),[])
