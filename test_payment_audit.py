import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "payment_audit.py"
LEFT = ROOT / "examples" / "left.csv"
RIGHT = ROOT / "examples" / "right.csv"
HEADER = LEFT.read_text(encoding="utf-8").splitlines()[0]


def run(left, right):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(left), str(right)],
        capture_output=True, text=True, check=False,
    )


class AuditTests(unittest.TestCase):
    def test_demo_counts_locations_and_read_only(self):
        before = (LEFT.read_bytes(), RIGHT.read_bytes())
        result = run(LEFT, RIGHT)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["valid_records"], 10)
        self.assertEqual(report["invalid"], [])
        for key, line in (("repeated_identity", 2), ("conflicting_identity", 3), ("review_missing_id", 5)):
            self.assertEqual(report[key], [[{"file": "left", "line": line}, {"file": "right", "line": line}]])
        self.assertEqual(report["unmatched"], [
            {"file": "left", "line": 4}, {"file": "left", "line": 6},
            {"file": "right", "line": 4}, {"file": "right", "line": 6},
        ])
        self.assertEqual((LEFT.read_bytes(), RIGHT.read_bytes()), before)
        self.assertEqual(run(LEFT, RIGHT).stdout, result.stdout)

    def test_bad_rows_not_silently_discarded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            raw = "\n".join((
                HEADER,
                "synthetic,010,2026-12-19T00:00:00Z,payment,KGS,12.003,A",
                "synthetic,011,2026-12-19T00:00:00,payment,KGS,12,A",
                "too,few",
                "synthetic,012,2026-12-19T00:00:00Z,payment,KGS,0,A",
                "synthetic,013,2026-12-19T00:00:00Z,refund,KGS,12,A",
            )) + "\n"
            path.write_text(raw, encoding="utf-8-sig")
            result = run(LEFT, path)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual(report["valid_records"], 6)
            self.assertEqual([r["line"] for r in report["invalid"]], [2, 3, 4, 5])

    def test_bad_header_and_broken_quoting_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.csv"
            for data in ("not,a,header\n", HEADER + '\n"unclosed\n'):
                path.write_text(data, encoding="utf-8")
                result = run(LEFT, path)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_offset_bounds_and_valid_half_hour(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "offsets.csv"
            rows = [
                HEADER,
                "synthetic,101,2026-12-19T00:00:00+00:99,payment,KGS,1,A",
                "synthetic,102,2026-12-19T00:00:00+24:00,payment,KGS,1,B",
                "synthetic,103,2026-12-19T00:00:00-01:60,payment,KGS,1,C",
                "synthetic,001,2026-12-19T05:30:00+05:30,payment,KGS,100.00,A",
            ]
            path.write_text("\n".join(rows) + "\n", encoding="utf-8")
            result = run(LEFT, path)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual([r["line"] for r in report["invalid"]], [2, 3, 4])
            self.assertEqual(report["repeated_identity"], [[{"file": "left", "line": 2}, {"file": "right", "line": 5}]])
            self.assertEqual(report["valid_records"], 6)

    def test_same_file_is_rejected(self):
        result = run(LEFT, LEFT)
        self.assertEqual(result.returncode, 2)
        self.assertIn("two different", result.stderr)


if __name__ == "__main__":
    unittest.main()
