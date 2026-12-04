#!/usr/bin/env python3
"""Bundle source files into one dependency-free HTML application. No npm needed."""
from pathlib import Path
import argparse
import json
import re

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent

VERSION_PLACEHOLDER = '__AXION_VERSION__'
REPOSITORY_PLACEHOLDER = '__AXION_REPOSITORY__'


def _project_metadata(root: Path) -> dict:
    """Read name/version/repository from ``pyproject.toml`` (single source)."""
    try:
        text = (root / 'pyproject.toml').read_text(encoding='utf-8')
    except OSError:
        return {'version': '0.0.0', 'repository': ''}
    data = {}
    if tomllib is not None:
        try:
            data = tomllib.loads(text)
        except ValueError:
            data = {}
    project = data.get('project', {}) if isinstance(data, dict) else {}
    version = str(project.get('version', '0.0.0'))
    repository = ''
    urls = project.get('urls', {}) if isinstance(project, dict) else {}
    if isinstance(urls, dict):
        repository = str(urls.get('Repository', urls.get('repository', '')))
    if not project:
        match = re.search(r'(?m)^version\s*=\s*["\']([^"\']+)["\']', text)
        version = match.group(1) if match else version
    return {'version': version, 'repository': repository}


def build(output: Path) -> None:
    html = (ROOT / 'web/index.html').read_text(encoding='utf-8')
    css = (ROOT / 'web/styles/style.css').read_text(encoding='utf-8')
    html = re.sub(r'<link rel="stylesheet" href="styles/style.css"\s*/?>', lambda _: '<style>\n'+css+'\n</style>', html)
    worker = '\n'.join((ROOT / 'web/src' / name).read_text(encoding='utf-8') for name in ('math.js','geometry.js','model.js','exchange.js','iso286.js','production.js','kernel.js', 'constraints.js','spatial-constraints.js','dynamic-blocks.js','fonts.js','unicode-bidi.js','mtext.js','source-document.js','productivity.js','fields.js'))
    worker += '\n' + re.sub(r"importScripts\([^;]+;", '', (ROOT / 'web/src/io-worker.js').read_text(encoding='utf-8'))
    script_data = json.dumps(worker).replace('</', '<\\/')
    html = html.replace('</head>', '<script>window.AXION_WORKER_SOURCE='+script_data+';</script>\n</head>')
    def inline(match):
        source = (ROOT / 'web/src' / match.group(1)).read_text(encoding='utf-8')
        source = re.sub(r'</script', r'<\\/script', source, flags=re.I)
        return '<script>\n'+source+'\n</script>'
    html = re.sub(r'<script src="src/([\w-]+\.js)"></script>', inline, html)
    meta = _project_metadata(ROOT)
    version = meta['version'].replace('"', '&quot;')
    repository = meta['repository'].replace('"', '&quot;')
    # Targeted replacement only: never rewrite the placeholder inside inlined source.
    html = html.replace(f'window.AXION_VERSION="{VERSION_PLACEHOLDER}"', f'window.AXION_VERSION="{version}"')
    html = html.replace(f'window.AXION_REPOSITORY="{REPOSITORY_PLACEHOLDER}"', f'window.AXION_REPOSITORY="{repository}"')
    html = html.replace(f'name="axion-version" content="{VERSION_PLACEHOLDER}"', f'name="axion-version" content="{version}"')
    html = html.replace(f'name="axion-repository" content="{REPOSITORY_PLACEHOLDER}"', f'name="axion-repository" content="{repository}"')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding='utf-8')
    print(f'Built {output} ({output.stat().st_size:,} bytes)')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT / 'Axion.html')
    build(p.parse_args().out.resolve())
