import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('release_version', ROOT / 'scripts/verify_release_version.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ReleaseVersionTests(unittest.TestCase):
    def test_real_metadata_and_inconsistencies(self):
        with tempfile.TemporaryDirectory() as temp:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp)
                for name in ('.release-please-manifest.json', 'version.txt', 'project.yml', 'DockNet.xcodeproj/project.pbxproj'):
                    path = Path(name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text((ROOT / name).read_text())
                version = json.loads(Path('.release-please-manifest.json').read_text())['.']
                module.verify(version)
                with self.assertRaises(ValueError):
                    module.verify('99.99.99')
                Path('version.txt').write_text('99.99.99\n')
                with self.assertRaises(ValueError):
                    module.verify(version)
                Path('version.txt').write_text(version + '\n')
                project = Path('DockNet.xcodeproj/project.pbxproj')
                project.write_text(project.read_text().replace(version, '99.99.99', 1))
                with self.assertRaises(ValueError):
                    module.verify(version)
            finally:
                os.chdir(old_cwd)


if __name__ == '__main__':
    unittest.main()
