# Third-party notices

## InventCraft (formerly DATUM)

Source: https://github.com/Artis-98/inventcraft (MIT). The parametric part
workflow in `tools/part_model.py` uses the following ideas and data shapes from
InventCraft, adapted for Axion's stateless JSON worker protocol and
CadQuery kernel:

- geometric topology fingerprints with tolerant re-binding (`ShapeRef`),
  instead of permanent reliance on topology indices;
- chained per-feature hashes with prefix caching ("rebuild from the first
  changed feature") and an end-of-part rollback marker;
- per-feature failure containment: a failed feature is reported and skipped
  while later features continue on the last good body;
- volume-checked coplanar face unification after boolean joins;
- sweep / loft feature ideas in `tools/part_features.py`, adapted from
  InventCraft `datum/core/kernel.py` `sweep_h`/`loft_h` and
  `datum/core/features.py` `SweepFeature`/`LoftFeature`.
- sketch planar-region detection `extract_profiles_regions` in
  `tools/part_sketch.py`, adapted from InventCraft
  `datum/core/kernel.py` `sketch_regions_faces`, `_split_at_intersections`,
  `_bounding_only`, `_host_face`, `_touches_border`
  (`Adapted from Artis-98/inventcraft (MIT)`).

MIT License

Copyright (c) 2026 SIA IITEG

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Bundled JavaScript libraries

- `bidi-shaper` — bidirectional text shaping used by the MTEXT renderer.
  Source: https://github.com/chearon/bidi-shaper. MIT licence.
- `iso286.js` — ISO 286 tolerance fit tables. Source: project-local implementation;
  data derived from ISO 286-1/286-2. Licence: MIT for the JavaScript wrapper.

## Optional external tools and engines

- LibreDWG — DWG/DXF converters (`dwg2dxf`, `dxf2dwg`), downloaded separately
  by `install.bat` / `install.sh`. GPL licence; the app only invokes the
  executables and does not redistribute binary code.
- CadQuery 2.8.0 and the OpenCascade (OCCT) bindings (`cadquery-ocp`) — optional
  local B-rep engine installed from `requirements-kernel.txt`. CadQuery is
  Apache-2.0; OCCT is LGPL-2.1-or-later with exception. Axion calls them through
  a subprocess/JSON protocol and does not vendor their source into this repo.
