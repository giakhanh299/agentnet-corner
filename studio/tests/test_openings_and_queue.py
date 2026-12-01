import ast
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

STUDIO = Path(__file__).resolve().parents[1]
loader = importlib.util.spec_from_file_location("build_stickman_queue", STUDIO / "build_stickman_queue.py")
builder = importlib.util.module_from_spec(loader)
loader.loader.exec_module(builder)


class OpeningAndQueueTests(unittest.TestCase):
    def test_conversion_preserves_all_narration_in_order(self):
        scenes = [{"id": i, "voiceover": f"Nội dung nguyên gốc {i}."} for i in range(1, 12)]
        spec = {"title": "Ví dụ", "scenes": scenes}
        result = builder.convert(spec, "td01_test")
        self.assertEqual(" ".join(b["spoken"] for b in result["beats"]),
                         " ".join(s["voiceover"] for s in scenes))
        self.assertEqual(result["template"], "stickman")

    def test_existing_finance_openings_are_questions_then_original_body(self):
        paths = sorted(builder.ORIGINALS.glob("td*/episode.json"))
        self.assertEqual(len(paths), 10)
        for path in paths:
            spec = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(spec["intro_question"].startswith("Bạn có bao giờ tự hỏi"))
            self.assertEqual(spec["scenes"][0]["voiceover"],
                             spec["intro_question"] + " " + spec["scenes"][0]["narration_body"])
            self.assertEqual(len(spec["scenes"]), 11)

    def test_render_revision_missing_or_changed_cannot_skip_new_script(self):
        path = STUDIO / "pipeline" / "postprod_muse_videos.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "matches_script_revision")
        env = {"Path": Path, "json": json}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), env)
        matches = env[node.name]
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "qc_report.json"
            self.assertFalse(matches(report, "new"))
            report.write_text(json.dumps({"source_spec_sha256": "old"}))
            self.assertFalse(matches(report, "new"))
            report.write_text(json.dumps({"source_spec_sha256": "new"}))
            self.assertTrue(matches(report, "new"))


if __name__ == "__main__":
    unittest.main()
