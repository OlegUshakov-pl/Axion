/* Axion — camera-driven ViewCube. Plain JavaScript, no dependencies. */
(function (root) {
    'use strict';
    const K = root.Axion;
    if (!K || !K.Math || !K.Camera)
        return;
    const V = K.Math.V;
    const NS = 'http://www.w3.org/2000/svg';
    const CX = 60, CY = 56, SCALE = 22, DEG = Math.PI / 180;
    const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
    const $ = id => document.getElementById(id);

    /* Mirrors K.Camera.setView() so cube clicks land on exactly the same presets. */
    const PRESETS = { top: [-90, 90], bottom: [-90, -90], front: [-90, 0], back: [90, 0], right: [0, 0], left: [180, 0], iso: [-48, 32] };
    const FACES = [
        { name: 'top', label: 'TOP', normal: [0, 0, 1] },
        { name: 'bottom', label: 'BOTTOM', normal: [0, 0, -1] },
        { name: 'front', label: 'FRONT', normal: [0, -1, 0] },
        { name: 'back', label: 'BACK', normal: [0, 1, 0] },
        { name: 'right', label: 'RIGHT', normal: [1, 0, 0] },
        { name: 'left', label: 'LEFT', normal: [-1, 0, 0] }
    ];
    const VERTICES = [];
    /* Z-major order keeps an upper corner first in the hit-test list. */
    for (const z of [1, -1])
        for (const y of [-1, 1])
            for (const x of [-1, 1])
                VERTICES.push([x, y, z]);
    const nameOf = dir => FACES.filter(f => V.dot(f.normal, dir) > .45).map(f => f.name).join('-');
    const EDGES = [];
    for (let i = 0; i < VERTICES.length; i++)
        for (let j = i + 1; j < VERTICES.length; j++) {
            const a = VERTICES[i], b = VERTICES[j];
            if ([0, 1, 2].filter(k => a[k] !== b[k]).length !== 1)
                continue;
            const dir = V.norm(V.add(a, b));
            EDGES.push({ a, b, mid: V.mul(V.add(a, b), .5), dir, name: nameOf(dir) });
        }
    const CORNERS = VERTICES.map(v => ({ v, dir: V.norm(v), name: nameOf(V.norm(v)) }));

    function svgEl(tag, cls, attrs) {
        const node = document.createElementNS(NS, tag);
        if (cls)
            node.setAttribute('class', cls);
        for (const key in attrs)
            node.setAttribute(key, attrs[key]);
        return node;
    }
    function dirFromAngles(yaw, pitch) {
        const c = Math.cos(pitch);
        return [Math.cos(yaw) * c, Math.sin(yaw) * c, Math.sin(pitch)];
    }
    /* Camera convention in math.js: right is horizontal, up = n x right. */
    function basisFromDirection(dir, yaw) {
        const n = V.norm(dir);
        const horizontal = Math.hypot(n[0], n[1]);
        let right;
        if (horizontal < 1e-8) {
            const a = yaw === undefined ? -Math.PI / 2 : yaw;
            right = [-Math.sin(a), Math.cos(a), 0];
        }
        else
            right = V.norm([-n[1], n[0], 0]);
        return { right, up: V.cross(n, right), n };
    }
    function quatFromBasis(b) {
        const m00 = b.right[0], m01 = b.up[0], m02 = b.n[0];
        const m10 = b.right[1], m11 = b.up[1], m12 = b.n[1];
        const m20 = b.right[2], m21 = b.up[2], m22 = b.n[2];
        const trace = m00 + m11 + m22;
        let s, q;
        let w, x, y, z;
        if (trace > 0) {
            s = .5 / Math.sqrt(trace + 1);
            w = .25 / s; x = (m21 - m12) * s; y = (m02 - m20) * s; z = (m10 - m01) * s;
        }
        else if (m00 > m11 && m00 > m22) {
            s = 2 * Math.sqrt(1 + m00 - m11 - m22);
            w = (m21 - m12) / s; x = .25 * s; y = (m01 + m10) / s; z = (m02 + m20) / s;
        }
        else if (m11 > m22) {
            s = 2 * Math.sqrt(1 + m11 - m00 - m22);
            w = (m02 - m20) / s; x = (m01 + m10) / s; y = .25 * s; z = (m12 + m21) / s;
        }
        else {
            s = 2 * Math.sqrt(1 + m22 - m00 - m11);
            w = (m10 - m01) / s; x = (m02 + m20) / s; y = (m12 + m21) / s; z = .25 * s;
        }
        q = [x, y, z, w];
        return V.norm(q);
    }
    function quatSlerp(a, b, t) {
        let dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
        let target = b;
        if (dot < 0) {
            target = b.map(v => -v);
            dot = -dot;
        }
        if (dot > .9995)
            return V.norm(V.lerp(a, target, t));
        const theta = Math.acos(clamp(dot, -1, 1)), sin = Math.sin(theta);
        const wa = Math.sin((1 - t) * theta) / sin, wb = Math.sin(t * theta) / sin;
        return V.norm([a[0] * wa + target[0] * wb, a[1] * wa + target[1] * wb, a[2] * wa + target[2] * wb, a[3] * wa + target[3] * wb]);
    }
    function quatRotate(q, v) {
        const x = q[0], y = q[1], z = q[2], w = q[3];
        const tx = 2 * (y * v[2] - z * v[1]);
        const ty = 2 * (z * v[0] - x * v[2]);
        const tz = 2 * (x * v[1] - y * v[0]);
        return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx];
    }
    function faceCorners(normal) {
        const axis = normal.findIndex(v => Math.abs(v) > .5);
        const other = [0, 1, 2].filter(k => k !== axis);
        const a = [0, 0, 0], b = [0, 0, 0];
        a[other[0]] = b[other[1]] = 1;
        return [V.sub(V.sub(normal, a), b), V.sub(V.add(normal, a), b), V.add(V.add(normal, a), b), V.sub(V.add(normal, b), a)];
    }
    const pointsAttr = pts => pts.map(p => p[0].toFixed(2) + ',' + p[1].toFixed(2)).join(' ');

    class ViewCube {
        constructor(app, root) {
            this.app = app;
            this.root = root;
            this.svg = root.querySelector('svg');
            this.facesG = this.svg.querySelector('.cube-faces');
            this.edgesG = this.svg.querySelector('.cube-edges');
            this.cornersG = this.svg.querySelector('.cube-corners');
            this.lastRevision = -1;
            this.lastHidden = null;
            this.anim = null;
            this.drag = null;
            this.suppressClick = false;
            this.faces = FACES.map(face => {
                const g = svgEl('g', 'cube-face', { tabindex: '0', role: 'button', 'data-view': face.name, 'data-preset': face.name, 'aria-label': face.label + ' view' });
                const poly = svgEl('polygon');
                const text = svgEl('text');
                text.textContent = face.label;
                g.append(poly, text);
                this.facesG.append(g);
                return { def: face, g, poly, text };
            });
            this.edges = EDGES.map(edge => {
                const g = svgEl('g', 'cube-edge', { 'data-view': edge.name, 'data-dir': edge.dir.join(','), 'aria-label': edge.name.replaceAll('-', ' ') + ' edge view' });
                const line = svgEl('line', 'cube-edge-line');
                const hit = svgEl('line', 'cube-edge-hit');
                g.append(line, hit);
                this.edgesG.append(g);
                return { def: edge, g, line, hit };
            });
            this.corners = CORNERS.map(corner => {
                const g = svgEl('g', 'cube-corner', { 'data-view': corner.name, 'data-dir': corner.dir.join(','), 'aria-label': corner.name.replaceAll('-', ' ') + ' corner view' });
                const dot = svgEl('circle', 'cube-corner-dot', { r: 4 });
                const hit = svgEl('circle', 'cube-corner-hit', { r: 10 });
                g.append(dot, hit);
                this.cornersG.append(g);
                return { def: corner, g, dot, hit };
            });
            this.onClick = this.onClick.bind(this);
            this.onDblClick = this.onDblClick.bind(this);
            this.onKeyDown = this.onKeyDown.bind(this);
            this.onPointerDown = this.onPointerDown.bind(this);
            this.onPointerMove = this.onPointerMove.bind(this);
            this.onPointerUp = this.onPointerUp.bind(this);
            this.onPointerCancel = this.onPointerCancel.bind(this);
            root.addEventListener('click', this.onClick);
            root.addEventListener('dblclick', this.onDblClick);
            root.addEventListener('keydown', this.onKeyDown);
            root.addEventListener('pointerdown', this.onPointerDown);
            root.addEventListener('pointermove', this.onPointerMove);
            root.addEventListener('pointerup', this.onPointerUp);
            root.addEventListener('pointercancel', this.onPointerCancel);
            this.sync();
        }
        destroy() {
            this.cancelAnimation();
            const root = this.root;
            root.removeEventListener('click', this.onClick);
            root.removeEventListener('dblclick', this.onDblClick);
            root.removeEventListener('keydown', this.onKeyDown);
            root.removeEventListener('pointerdown', this.onPointerDown);
            root.removeEventListener('pointermove', this.onPointerMove);
            root.removeEventListener('pointerup', this.onPointerUp);
            root.removeEventListener('pointercancel', this.onPointerCancel);
            this.facesG.replaceChildren();
            this.edgesG.replaceChildren();
            this.cornersG.replaceChildren();
        }
        /* Single event-driven update: no loop runs while the camera is idle. */
        sync() {
            const cam = this.app.camera, hidden = !this.app.doc || !!this.app.sheet;
            if (this.root.hidden !== hidden)
                this.root.hidden = hidden;
            this.lastHidden = hidden;
            if (hidden || this.lastRevision === cam.revision)
                return;
            this.lastRevision = cam.revision;
            const right = cam.right, up = cam.up, n = cam.direction;
            const project = p => [CX + V.dot(right, p) * SCALE, CY - V.dot(up, p) * SCALE];
            const visibleFaces = this.faces.filter(f => V.dot(f.def.normal, n) > .02).sort((a, b) => V.dot(a.def.normal, n) - V.dot(b.def.normal, n));
            for (const entry of this.faces) {
                const face = entry.def, facing = V.dot(face.normal, n);
                if (facing <= .02) {
                    entry.g.style.display = 'none';
                    continue;
                }
                entry.g.style.display = '';
                this.facesG.append(entry.g);
                entry.poly.setAttribute('points', pointsAttr(faceCorners(face.normal).map(project)));
                const reference = Math.abs(face.normal[2]) > .9 ? [0, 1, 0] : [0, 0, 1];
                const v = V.norm(V.sub(reference, V.mul(face.normal, V.dot(reference, face.normal))));
                const u = V.cross(v, face.normal);
                const axis = Math.abs(V.dot(u, up)) >= Math.abs(V.dot(v, up)) ? u : v;
                const signed = V.dot(axis, up) < 0 ? V.mul(axis, -1) : axis;
                const center = project(face.normal), tip = project(V.add(face.normal, signed));
                const angle = Math.atan2(tip[0] - center[0], center[1] - tip[1]) / DEG;
                entry.text.setAttribute('x', center[0].toFixed(2));
                entry.text.setAttribute('y', center[1].toFixed(2));
                entry.text.setAttribute('transform', `rotate(${angle.toFixed(2)} ${center[0].toFixed(2)} ${center[1].toFixed(2)})`);
            }
            for (const entry of this.edges) {
                const edge = entry.def, shown = V.dot(edge.mid, n) > -.05;
                entry.g.style.display = shown ? '' : 'none';
                if (!shown)
                    continue;
                const a = project(edge.a), b = project(edge.b);
                for (const line of [entry.line, entry.hit]) {
                    line.setAttribute('x1', a[0].toFixed(2));
                    line.setAttribute('y1', a[1].toFixed(2));
                    line.setAttribute('x2', b[0].toFixed(2));
                    line.setAttribute('y2', b[1].toFixed(2));
                }
            }
            for (const entry of this.corners) {
                const shown = V.dot(entry.def.v, n) > .05;
                entry.g.style.display = shown ? '' : 'none';
                if (!shown)
                    continue;
                const p = project(entry.def.v);
                for (const circle of [entry.dot, entry.hit]) {
                    circle.setAttribute('cx', p[0].toFixed(2));
                    circle.setAttribute('cy', p[1].toFixed(2));
                }
            }
        }
        cancelAnimation() {
            if (this.anim) {
                cancelAnimationFrame(this.anim.frame);
                this.anim = null;
            }
        }
        setOrientation(yaw, pitch, rightOverride) {
            const cam = this.app.camera;
            cam.yaw = yaw;
            cam.pitch = clamp(pitch, -Math.PI / 2, Math.PI / 2);
            cam.rightOverride = (rightOverride && V.len(rightOverride) > 1e-9) ? V.norm(rightOverride) : null;
            cam.update();
            this.sync();
            this.app.invalidate();
        }
        /* Shortest-path quaternion slerp; yaw/pitch are extracted from the
           interpolated camera frame because K.Camera stores spherical angles. */
        animateToBasis(target, done) {
            this.cancelAnimation();
            const cam = this.app.camera;
            const from = quatFromBasis({ right: cam.right.slice(), up: cam.up.slice(), n: cam.direction.slice() });
            let to = quatFromBasis(target);
            if (from.reduce((sum, v, i) => sum + v * to[i], 0) < 0)
                to = to.map(v => -v);
            const start = performance.now(), duration = 320;
            const step = now => {
                const t = clamp((now - start) / duration, 0, 1);
                const eased = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
                const q = quatSlerp(from, to, eased);
                const right = quatRotate(q, [1, 0, 0]), n = quatRotate(q, [0, 0, 1]);
                this.setOrientation(Math.atan2(-right[0], right[1]), Math.asin(clamp(n[2], -1, 1)), right);
                if (t < 1)
                    this.anim.frame = requestAnimationFrame(step);
                else {
                    this.anim = null;
                    if (done)
                        done();
                }
            };
            this.anim = { frame: requestAnimationFrame(step) };
        }
        animateToPreset(name) {
            const preset = PRESETS[name] || PRESETS.iso;
            const yaw = preset[0] * DEG, pitch = preset[1] * DEG;
            this.animateToBasis(basisFromDirection(dirFromAngles(yaw, pitch), yaw), () => {
                this.setOrientation(yaw, pitch);
                this.app.workspace = name === 'top' || name === 'bottom' ? '2d' : '3d';
                const select = $('view-select');
                if (select)
                    select.value = name;
                this.app.refresh();
                this.app.log('View', name[0].toUpperCase() + name.slice(1) + ' view.');
            });
        }
        animateToDir(value, label) {
            const dir = value.split(',').map(Number);
            const basis = basisFromDirection(dir);
            this.animateToBasis(basis, () => {
                const n = basis.n;
                this.setOrientation(Math.atan2(n[1], n[0]), Math.asin(clamp(n[2], -1, 1)));
                this.app.workspace = '3d';
                if ($('view-select'))
                    $('view-select').value = 'iso';
                this.app.refresh();
                this.app.log('View', label.replaceAll('-', ' ') + ' view.');
            });
        }
        rotateView(direction) {
            const cam = this.app.camera;
            const yaw = cam.yaw + direction * Math.PI / 2, pitch = cam.pitch;
            this.animateToBasis(basisFromDirection(dirFromAngles(yaw, pitch)), () => {
                this.setOrientation(yaw, pitch);
                this.app.workspace = '3d';
                this.app.refresh();
                this.app.log('View', 'Rotated 90° ' + (direction > 0 ? 'right' : 'left') + '.');
            });
        }
        activate(node) {
            if (!node)
                return;
            if (node.dataset.preset)
                this.animateToPreset(node.dataset.preset);
            else
                this.animateToDir(node.dataset.dir, node.getAttribute('aria-label') || 'Custom');
        }
        onClick(e) {
            if (this.suppressClick) {
                this.suppressClick = false;
                e.preventDefault();
                e.stopImmediatePropagation();
                return;
            }
            const node = e.target.closest('[data-view]');
            if (!node || !this.root.contains(node))
                return;
            e.preventDefault();
            e.stopImmediatePropagation();
            this.activate(node);
        }
        onKeyDown(e) {
            if (e.key !== 'Enter' && e.key !== ' ')
                return;
            const node = e.target.closest('[data-view]');
            if (!node || !this.root.contains(node))
                return;
            e.preventDefault();
            e.stopImmediatePropagation();
            this.activate(node);
        }
        onDblClick(e) {
            if (e.target.closest('button'))
                return;
            e.preventDefault();
            e.stopPropagation();
            const cam = this.app.camera;
            cam.perspective = !cam.perspective;
            cam.update();
            this.app.refreshStatus();
            this.app.log('View', cam.perspective ? 'Perspective projection.' : 'Orthographic projection.');
            this.app.invalidate();
        }
        onPointerDown(e) {
            if (e.button !== 0 || e.target.closest('button'))
                return;
            this.cancelAnimation();
            // manual drag uses yaw/pitch convention; drop any interpolated override
            if (this.app?.camera) this.app.camera.rightOverride = null;
            this.drag = { id: e.pointerId, startX: e.clientX, startY: e.clientY, lastX: e.clientX, lastY: e.clientY, moved: false, captured: false };
            e.preventDefault();
        }
        onPointerMove(e) {
            const drag = this.drag;
            if (!drag || drag.id !== e.pointerId)
                return;
            const dx = e.clientX - drag.lastX, dy = e.clientY - drag.lastY;
            if (Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY) > 4) {
                drag.moved = true;
                /* Capture only after a real drag so ordinary clicks keep their
                   original SVG target (capture retargets the click to the div). */
                if (!drag.captured) {
                    drag.captured = true;
                    try { this.root.setPointerCapture(e.pointerId); }
                    catch { }
                }
            }
            if (drag.moved) {
                const cam = this.app.camera;
                cam.yaw -= dx * .007;
                cam.pitch = clamp(cam.pitch + dy * .007, -Math.PI / 2 + .002, Math.PI / 2 - .002);
                cam.update();
                this.app.workspace = '3d';
                this.sync();
                this.app.invalidate();
            }
            drag.lastX = e.clientX;
            drag.lastY = e.clientY;
        }
        onPointerUp(e) {
            if (!this.drag || this.drag.id !== e.pointerId)
                return;
            const moved = this.drag.moved;
            if (this.drag.captured)
                try { this.root.releasePointerCapture(e.pointerId); }
                catch { }
            this.drag = null;
            if (moved)
                this.suppressClick = true;
        }
        onPointerCancel(e) {
            if (this.drag && this.drag.id === e.pointerId)
                this.drag = null;
        }
    }
    K.ViewCube = ViewCube;
})(typeof window !== 'undefined' ? window : globalThis);
