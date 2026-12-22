import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import update_epss as epss


def scores(day, values, model="v1"):
    lines = [f"#model_version:{model},score_date:{day}T12:00:00Z", "cve,epss,percentile"]
    lines += [f"{cve},{score},0.5" for cve, score in values.items()]
    return ("\n".join(lines) + "\n").encode()


class UpdateTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.readme = self.root / "README.md"
        self.readme.write_text("<!-- summary:start --><!-- summary:end -->"
                               "<!-- rises:start --><!-- rises:end -->")

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_scores_file_is_a_byte_copy_of_the_source(self):
        data = scores("2026-01-01", {"CVE-2021-1000": 0.5})
        epss.update(self.root, data)
        self.assertEqual((self.root / epss.SCORES_FILE).read_bytes(), data)

    def test_reads_gzip_and_plain_files(self):
        data = scores("2026-01-01", {"CVE-2021-1000": 0.5})
        path = self.root / "source"
        for content in (data, gzip.compress(data)):
            path.write_bytes(content)
            self.assertEqual(epss.read_source(str(path)), data)

    def test_adds_one_history_row_per_day(self):
        epss.update(self.root, scores("2026-01-01", {"CVE-2021-1000": 0.5}))
        chart = (self.root / epss.CHART_FILE).read_text()
        epss.update(self.root, scores("2026-01-02", {"CVE-2021-1000": 0.95}))
        epss.update(self.root, scores("2026-01-02", {"CVE-2021-1000": 0.2}))
        self.assertEqual((self.root / epss.HISTORY_FILE).read_text().splitlines(), [
            "date,model_version,cves,epss_ge_0.1,epss_ge_0.5,epss_ge_0.9",
            "2026-01-01,v1,1,1,1,0", "2026-01-02,v1,1,1,0,0"])
        self.assertNotEqual((self.root / epss.CHART_FILE).read_text(), chart)

    def test_lists_rises(self):
        epss.update(self.root, scores("2026-01-01", {"CVE-2021-1000": 0.1, "CVE-2021-2000": 0.9}))
        epss.update(self.root, scores("2026-01-02", {
            "CVE-2021-1000": 0.4, "CVE-2021-2000": 0.8, "CVE-2026-3000": 0.9}))
        text = self.readme.read_text()
        self.assertIn("| 0.100 | 0.400 | +0.300 |", text)
        self.assertNotIn("CVE-2021-2000", text)
        self.assertNotIn("CVE-2026-3000", text)

    def test_does_not_compare_different_models(self):
        epss.update(self.root, scores("2026-01-01", {"CVE-2021-1000": 0.1}))
        epss.update(self.root, scores("2026-01-02", {"CVE-2021-1000": 0.4}, model="v2"))
        self.assertIn("not comparable", self.readme.read_text())

    def test_json_has_the_same_scores_as_the_csv(self):
        epss.write_release(self.root, scores("2026-01-01", {"CVE-2021-1000": 0.25}))
        content = (self.root / epss.JSON_FILE).read_bytes()
        document = json.loads(content)
        self.assertEqual(document["cves"], {"CVE-2021-1000": {"epss": 0.25, "percentile": 0.5}})
        self.assertEqual(document["metadata"]["score_date"], "2026-01-01")
        self.assertEqual(document["metadata"]["total_cves"], 1)
        self.assertEqual(gzip.decompress((self.root / f"{epss.JSON_FILE}.gz").read_bytes()),
                         content)
        self.assertEqual((self.root / "TAG").read_text(), "scores-2026-01-01")

    def test_repeated_download_changes_nothing(self):
        data = scores("2026-01-01", {"CVE-2021-1000": 0.5})
        self.assertTrue(epss.update(self.root, data))
        before = self.snapshot()
        self.assertFalse(epss.update(self.root, data))
        self.assertEqual(self.snapshot(), before)

    def test_refuses_bad_sources(self):
        many = {f"CVE-2021-{n}": 0.1 for n in range(1000, 1010)}
        epss.update(self.root, scores("2026-01-02", many))
        before = self.snapshot()
        for data in (scores("2026-01-01", many), scores("2026-01-03", {"CVE-2021-1000": 0.1}),
                     scores("2026-01-03", {}), b"<html>error</html>"):
            with self.assertRaises(ValueError):
                epss.update(self.root, data)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
