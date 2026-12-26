#!/usr/bin/env python3
"""Structured worker for `part/rebuild`. The server runs it in a bounded process."""
from __future__ import annotations

import json
import os
import sys


def main():
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (6 * 1024 ** 3, 6 * 1024 ** 3))
        resource.setrlimit(resource.RLIMIT_CPU, (55, 55))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 ** 2, 64 * 1024 ** 2))
    except (ImportError, ValueError, OSError):
        pass  # Windows uses the server's wall-clock and request/response limits.
    original = os.dup(1)
    os.dup2(2, 1)
    try:
        raw = sys.stdin.buffer.read(64 * 1024 * 1024 + 1)
        if len(raw) > 64 * 1024 * 1024:
            raise ValueError('Request exceeds 64 MiB.')
        request = json.loads(raw)
        if not isinstance(request, dict) or 'part' not in request:
            raise ValueError('Expected a part/rebuild request with a "part" object.')
        from part_model import rebuild
        response = {'result': rebuild(request['part'], request.get('tolerance', 0.1))}
    except ImportError:
        response = {'error': 'Optional OpenCascade engine is not installed. Install requirements-kernel.txt locally.'}
    except Exception as exc:
        response = {'error': (str(exc) or type(exc).__name__)[:2000]}
    with os.fdopen(original, 'w', encoding='utf-8') as output:
        json.dump(response, output, allow_nan=False)
        output.write('\n')


if __name__ == '__main__':
    main()
