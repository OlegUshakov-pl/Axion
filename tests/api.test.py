#!/usr/bin/env python3
"""Local JSON API tests: create, open, save, command dispatch and security."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from axion.server.app import create_server

results = []


def test(name, fn):
    try:
        fn()
        results.append({'name': name, 'status': 'passed'})
        print('PASS', name, flush=True)
    except Exception as error:
        results.append({'name': name, 'status': 'failed', 'error': repr(error)})
        print('FAIL', name, repr(error), flush=True)


def eq(a, b):
    assert a == b, (a, b)


def make_client(server):
    url = f'http://127.0.0.1:{server.server_port}'

    def request(path='/', method='GET', body=None, headers=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode('utf-8')
            headers = {'Content-Type': 'application/json', 'X-Axion-Client': '1', **(headers or {})}
        req = urllib.request.Request(url + path, data=body, method=method, headers=headers or {})
        try:
            response = urllib.request.urlopen(req, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read()
            try:
                data = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                data = raw
            return response.status, data, dict(response.headers)

    return request


server = create_server(0)
server.daemon_threads = True
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
request = make_client(server)

try:
    def health():
        status, data, headers = request('/api/health')
        eq(status, 200)
        eq(data['status'], 'ok')
        eq(data['application'], 'Axion')
        assert isinstance(data['kernel'], bool)
        eq(headers['X-Frame-Options'], 'DENY')
        import tomllib
        expected_version = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
        eq(data['version'], expected_version)

    def static_app():
        status, body, headers = request('/')
        eq(status, 200)
        assert b'Axion' in body
        eq(headers['X-Content-Type-Options'], 'nosniff')

    def create_and_round_trip():
        status, info, _ = request('/api/document/new', 'POST',
                                  {'type': 'part', 'name': 'Bracket'})
        eq(status, 200)
        eq(info['type'], 'part')
        eq(info['name'], 'Bracket')
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            target = Path(folder) / 'bracket.axprt'
            status, saved, _ = request('/api/document/save', 'POST', {'path': str(target)})
            eq(status, 200)
            assert target.is_file()
            status, opened, _ = request('/api/document/open', 'POST', {'path': str(target)})
            eq(status, 200)
            eq(opened['uuid'], info['uuid'])
            eq(opened['type'], 'part')

    def command_dispatch():
        status, info, _ = request('/api/command', 'POST',
                                  {'command': 'document.new',
                                   'args': {'type': 'drawing', 'name': 'Sheet'}})
        eq(status, 200)
        eq(info['type'], 'drawing')
        status, current, _ = request('/api/command', 'POST',
                                     {'command': 'document.info', 'args': {}})
        eq(status, 200)
        eq(current['uuid'], info['uuid'])
        status, error, _ = request('/api/command', 'POST',
                                   {'command': 'unknown.command', 'args': {}})
        eq(status, 404)
        assert 'error' in error

    def geometry_and_projection():
        status, _, _ = request('/api/command', 'POST', {'command': 'document.new',
                                                        'args': {'type': 'drawing', 'name': 'View'}})
        eq(status, 200)
        status, result, _ = request('/api/command', 'POST', {
            'command': 'document.open',
            'args': {'data': __import__('base64').b64encode(json.dumps({
                'format': 'kestrel-cad', 'version': 4, 'name': 'Mesh sheet', 'units': 'mm',
                'entities': [{'id': 'm1', 'type': 'MESH', 'vertices': [
                    [0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], 'faces': [[0, 1, 2], [0, 2, 3]]}],
            }).encode()).decode()}
        })
        eq(status, 200)
        status, geometry, _ = request('/api/geometry')
        eq(status, 200)
        eq(geometry['bodyCount'], 1)
        eq(len(geometry['meshes'][0]['vertices']), 4)
        status, projected, _ = request('/api/view/project', 'POST', {'direction': 'top'})
        eq(status, 200)
        assert projected['polylines']
        eq(projected['direction'], 'top')

    def rebuild_is_honest_without_a_forced_kernel():
        status, result, _ = request('/api/rebuild', 'POST', {
            'part': {'version': 1, 'features': [], 'parameters': [], 'sketches': []},
        })
        assert status in (200, 503), result
        if status == 503:
            assert 'kernel' in result['error'].lower()

    def section_is_honest_without_native_bodies():
        status, result, _ = request('/api/view/section', 'POST',
                                    {'origin': [0, 0, 0], 'normal': [0, 0, 1]})
        assert status in (422, 503), result
        assert 'error' in result

    def local_boundary():
        eq(request(headers={'Host': 'external.example'})[0], 403)
        eq(request(headers={'Origin': 'https://external.example'})[0], 403)
        eq(request('/api/document/new', 'POST', b'{}')[0], 403)
        eq(request('/api/unknown')[0], 404)
        eq(request('/tests/')[0], 403)

    def legacy_launcher_exposes_the_api():
        spec = importlib.util.spec_from_file_location('axion_launcher_check', ROOT / 'tools/serve.py')
        bridge = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge)
        legacy = bridge.ThreadingHTTPServer(('127.0.0.1', 0), bridge.Handler)
        legacy.daemon_threads = True
        worker = threading.Thread(target=legacy.serve_forever, daemon=True)
        worker.start()
        try:
            legacy_request = make_client(legacy)
            status, data, _ = legacy_request('/api/health')
            eq(status, 200)
            eq(data['application'], 'Axion')
            status, data, _ = legacy_request('/api/document/new', 'POST',
                                              {'type': 'assembly', 'name': 'Asm'})
            eq(status, 200)
            eq(data['type'], 'assembly')
        finally:
            legacy.shutdown()
            legacy.server_close()
            worker.join(timeout=3)

    test('GET /api/health reports the local API', health)
    test('Static frontend still served with security headers', static_app)
    test('Document create, save and open round-trip', create_and_round_trip)
    test('Single command dispatcher', command_dispatch)
    test('Geometry and projected view from the core', geometry_and_projection)
    test('Rebuild reports kernel availability honestly', rebuild_is_honest_without_a_forced_kernel)
    test('Section reports missing native bodies or kernel', section_is_honest_without_native_bodies)
    test('Local-only security boundary is enforced', local_boundary)
    test('Legacy launcher exposes the new API', legacy_launcher_exposes_the_api)
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)

report = {
    'suite': 'Axion local JSON API',
    'passed': sum(entry['status'] == 'passed' for entry in results),
    'failed': sum(entry['status'] == 'failed' for entry in results),
    'tests': results,
}
out = ROOT / 'tests/results'
out.mkdir(exist_ok=True)
(out / 'api-results.json').write_text(json.dumps(report, indent=2))
raise SystemExit(bool(report['failed']))
