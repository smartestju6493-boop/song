"""
pytest configuration.

Points the template and vocal-preset stores at temporary copies *before* any
app module is imported, so running the test suite never rewrites the real
templates.json / vocal_presets.json in the project folder.
"""

import os
import shutil
import tempfile

_ROOT = os.path.dirname(os.path.abspath(__file__))
_TMP_DIR = tempfile.mkdtemp(prefix="lyricflow-tests-")

for _env, _name in (
    ("LYRICFLOW_TEMPLATES_FILE", "templates.json"),
    ("LYRICFLOW_VOCAL_PRESETS_FILE", "vocal_presets.json"),
):
    _dst = os.path.join(_TMP_DIR, _name)
    shutil.copyfile(os.path.join(_ROOT, _name), _dst)
    os.environ[_env] = _dst


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TMP_DIR, ignore_errors=True)
