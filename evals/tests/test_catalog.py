"""Catalog contracts: the rule pairs and the review skills generated from them."""

import re
import subprocess
import sys
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "tools" / "build_review_skills.py"


class ReviewSkillTests(unittest.TestCase):
    def test_committed_review_skills_match_the_rules(self):
        """Reject invalid rule pairs, broken links and stale generated indexes."""
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--check"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class ReleaseTests(unittest.TestCase):
    def test_version_and_bootstrap_match_public_catalog(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        self.assertRegex(version, r'^\d+\.\d+\.\d+$')
        self.assertIn(f'**Catalog version:** `{version}`', readme)
        skill = 'skills/setup-python-harness/SKILL.md'
        self.assertTrue((ROOT / skill).is_file())
        self.assertIn(f'https://raw.githubusercontent.com/pavelmaksimov/python-harness/master/{skill}', readme)

    def test_installable_rows_have_sources_and_existing_artifacts(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        sources = (ROOT / 'SOURCES.md').read_text(encoding='utf-8')
        documented = set(re.findall(r'^\| `([\w-]+)` \| .*https?://', sources, re.M))
        rows = [line for line in readme.splitlines() if '| installable |' in line]
        self.assertTrue(rows)
        for row in rows:
            with self.subTest(identifier=row.split('|')[1]):
                self.assertIn(row.split('`')[1], documented)
                paths = re.findall(r'`(harnesses/[^`]+)`', row)
                self.assertTrue(paths)
                for path in paths:
                    self.assertTrue((ROOT / path).exists(), path)
