# Tests for reqsquat. Run with "python3 -m unittest discover -s tests" from
# the repository root. Each test asserts real behaviour of the scanner and
# the CLI rather than a mock.

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

# Import the package from the repository root, not from an installed copy.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reqsquat import POPULAR_NAMES, classify, edit_distance, normalize, parse_requirement
from reqsquat.cli import main
from reqsquat.core import scan_text


class NormalizeTests(unittest.TestCase):
    def test_lowercases_and_collapses_separators(self):
        self.assertEqual(normalize("Django"), "django")
        self.assertEqual(normalize("python_dotenv"), "python-dotenv")
        self.assertEqual(normalize("Pillow.Image__Tools"), "pillow-image-tools")

    def test_known_name_survives_separator_change(self):
        self.assertIn(normalize("PyYAML"), POPULAR_NAMES)
        self.assertIn(normalize("scikit_learn"), POPULAR_NAMES)


class ParseTests(unittest.TestCase):
    def test_plain_name(self):
        self.assertEqual(parse_requirement("requests\n"), "requests")

    def test_extras_and_version(self):
        self.assertEqual(parse_requirement("requests[socks]>=2.31.0"), "requests")
        self.assertEqual(parse_requirement("django==4.2; python_version<'3.12'"), "django")

    def test_comments_and_options_are_skipped(self):
        for line in ["", "   ", "# a comment", "-r other.txt", "--index-url https://example.test/simple", "https://example.test/pkg.tar.gz"]:
            self.assertIsNone(parse_requirement(line), line)

    def test_trailing_comment_is_dropped(self):
        self.assertEqual(parse_requirement("flask  # web framework"), "flask")


class DistanceTests(unittest.TestCase):
    def test_transposition_costs_one(self):
        self.assertEqual(edit_distance("reqeusts", "requests", limit=2), 1)

    def test_substitution_costs_one(self):
        self.assertEqual(edit_distance("djanga", "django", limit=2), 1)

    def test_unrelated_names_exceed_the_limit(self):
        self.assertGreater(edit_distance("flask", "kubernetes"), 1)


class ClassifyTests(unittest.TestCase):
    def test_popular_name_is_clean(self):
        for name in ["requests", "numpy", "sqlalchemy", "psycopg2-binary"]:
            self.assertIsNone(classify(name), name)

    def test_typo_points_at_the_real_project(self):
        verdict = classify("reqeusts")
        self.assertIsNotNone(verdict)
        self.assertEqual(verdict[0], "requests")

    def test_digit_lookalike_is_reported_with_distance_zero(self):
        verdict = classify("r3quests")
        self.assertIsNotNone(verdict)
        self.assertEqual(verdict[0], "requests")
        self.assertEqual(verdict[1], 0)


class ScanTests(unittest.TestCase):
    def test_clean_file_has_no_findings(self):
        text = "\n".join(["requests==2.31.0", "flask", "numpy>=1.26", "# note", ""])
        self.assertEqual(scan_text(text), [])

    def test_findings_carry_the_line_number(self):
        text = "\n".join(["flask", "", "reqeusts==2.31.0", "numpy"])
        findings = scan_text(text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["line"], 3)
        self.assertEqual(findings[0]["name"], "reqeusts")
        self.assertEqual(findings[0]["closest"], "requests")

    def test_each_suspicious_line_reported_once(self):
        text = "\n".join(["reqeusts", "reqeusts[socks]", "djanga"])
        findings = scan_text(text)
        self.assertEqual([f["line"] for f in findings], [1, 2, 3])


class CliTests(unittest.TestCase):
    def write(self, directory, name, text):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_clean_file_exits_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write(directory, "requirements.txt", "flask\nnumpy\n")
            code, out, _ = self.run_cli([path])
        self.assertEqual(code, 0)
        self.assertIn("no suspicious requirement names", out)

    def test_typo_file_exits_one_and_prints_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write(directory, "requirements.txt", "flask\nreqeusts\n")
            code, out, _ = self.run_cli([path])
        self.assertEqual(code, 1)
        self.assertIn("%s:2: reqeusts -> requests" % path, out)
        self.assertIn("1 suspicious requirement in %s" % path, out)

    def test_json_output_is_parseable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write(directory, "requirements.txt", "djanga\n")
            code, out, _ = self.run_cli([path, "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload[0]["findings"][0]["name"], "djanga")

    def test_missing_file_exits_two(self):
        code, _, err = self.run_cli([os.path.join(tempfile.gettempdir(), "reqsquat-does-not-exist.txt")])
        self.assertEqual(code, 2)
        self.assertIn("No such file", err)


if __name__ == "__main__":
    unittest.main()
