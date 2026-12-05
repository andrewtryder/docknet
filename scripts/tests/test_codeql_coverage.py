import csv
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]


class CoverageTests(unittest.TestCase):
    def test_archive_and_semantic_coverage_fail_closed(self):
        paths = subprocess.check_output(['git', 'ls-files', 'DockNet/*.swift', 'DockNet/**/*.swift'], cwd=ROOT, text=True).splitlines()
        self.assertTrue(paths)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / 'sources.zip'
            coverage = Path(temp) / 'coverage.csv'
            def verify(script, argument):
                return subprocess.run(['python3', str(ROOT / 'scripts' / script), str(argument)], cwd=ROOT, capture_output=True).returncode
            with zipfile.ZipFile(archive, 'w') as output:
                for path in paths:
                    output.writestr(path, '// source')
            self.assertEqual(verify('verify_codeql_sources.py', archive), 0)
            with zipfile.ZipFile(archive, 'w') as output:
                for path in paths[1:]:
                    output.writestr(path, '// source')
            self.assertNotEqual(verify('verify_codeql_sources.py', archive), 0)
            def write(rows):
                with coverage.open('w', newline='') as output:
                    writer = csv.writer(output)
                    writer.writerow(['col0', 'col1', 'col2'])
                    writer.writerows(rows)
            rows = [(path, 1, 0) for path in paths]
            write(rows)
            self.assertEqual(verify('verify_codeql_coverage.py', coverage), 0)
            write(rows[1:])
            self.assertNotEqual(verify('verify_codeql_coverage.py', coverage), 0)
            write([(paths[0], 1, 1), *rows[1:]])
            self.assertNotEqual(verify('verify_codeql_coverage.py', coverage), 0)


if __name__ == '__main__':
    unittest.main()
