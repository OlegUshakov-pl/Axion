#!/usr/bin/env python3
"""Version single-source-of-truth: pyproject.toml drives the app and About."""
from __future__ import annotations

import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / 'tools'))

results = []


def test(name, fn):
    try:
        fn()
        results.append({'name': name, 'status': 'passed'})
        print('PASS', name, flush=True)
    except Exception as error:
        results.append({'name': name, 'status': 'failed', 'error': repr(error)})
        print('FAIL', name, repr(error), flush=True)


def pyproject_version() -> str:
    return tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']


def package_version_matches():
    import axion
    assert axion.__version__ == pyproject_version(), (axion.__version__, pyproject_version())


def build_embeds_version_and_not_placeholder():
    from build import build, VERSION_PLACEHOLDER  # type: ignore
    version = pyproject_version()
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / 'Axion.html'
        build(out)
        html = out.read_text(encoding='utf-8')
    assert VERSION_PLACEHOLDER not in html
    assert f'window.AXION_VERSION="{version}"' in html
    assert "version: '1.0.0'" not in html
    assert "version: '" + version + "'" not in html  # not hardcoded as a JS literal


def test_version_source_is_pyproject():
    import tomllib  # noqa: F401
    assert 'version' in tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']


test('package __version__ matches pyproject.toml', package_version_matches)
test('pyproject.toml is the version source', test_version_source_is_pyproject)
test('build embeds the version and removes placeholders', build_embeds_version_and_not_placeholder)

failed = sum(r['status'] == 'failed' for r in results)
report_dir = ROOT / 'tests/results'
report_dir.mkdir(exist_ok=True)
(report_dir / 'version-results.json').write_text(
    __import__('json').dumps({'passed': len(results) - failed, 'failed': failed, 'tests': results}, indent=2) + '\n')
