// A point-cloud scan in place of a project's hero photo (first used for Dialog (herci)).
// <canvas class="hero-scan" data-src="….bin.gz"> sits over the hero <img> (or the still in the work list), which stays as the still and the fallback.
// The view turns a little as the page scrolls and can be dragged sideways. It draws only when the view changes.
(() => {
  const INK = [0.08, 0.075, 0.07], BG = [0xe8 / 255, 0xe5 / 255, 0xde / 255];
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const VS = `attribute vec3 q; attribute float it;
    uniform mat4 view, proj; uniform vec3 o; uniform float sc, size;
    varying float vI; varying float vD;
    void main() { vec4 mv = view * vec4(o + q * sc, 1.); vD = -mv.z; vI = it;
      gl_PointSize = size * clamp(14. / vD, .55, 1.6); gl_Position = proj * mv; }`;
  const FS = `precision mediump float; uniform vec3 ink; uniform float fade; varying float vI; varying float vD;
    void main() { vec2 c = gl_PointCoord - .5; if (dot(c, c) > .25) discard;
      float a = clamp(vI * (1.15 - smoothstep(20., 140., vD) * .55), 0., 1.) * fade;
      gl_FragColor = vec4(ink, a * .82); }`;

  async function load(url) {
    const res = await fetch(url);
    let b = new Uint8Array(await res.arrayBuffer());
    if (b[0] === 0x1f && b[1] === 0x8b) b = new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    if (String.fromCharCode(b[0], b[1], b[2], b[3]) !== 'SKN2') throw new Error('not a scan');
    const head = new Float32Array(b.buffer.slice(b.byteOffset + 4, b.byteOffset + 68));
    const n = head[0] | 0, q = new Int16Array(n * 3), p = 68;
    for (let a = 0; a < 3; a++) {
      const lo = p + a * 2 * n, hi = lo + n;
      for (let i = 0; i < n; i++) q[i * 3 + a] = b[lo + i] | (b[hi + i] << 8);   // stores into int16: sign comes back by itself
    }
    return { n, q, it: b.subarray(p + 6 * n, p + 7 * n), sc: head[1], o: head.subarray(2, 5), pivot: head.subarray(5, 8), rest: head.subarray(8, 11), pitch: head[11], fov: head[12] };
  }

  const mul = (a, b) => { const r = new Float32Array(16); for (let c = 0; c < 4; c++) for (let w = 0; w < 4; w++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + w] * b[c * 4 + k]; r[c * 4 + w] = s; } return r; };
  const rotX = t => { const c = Math.cos(t), s = Math.sin(t); return new Float32Array([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]); };
  const rotY = t => { const c = Math.cos(t), s = Math.sin(t); return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]); };
  const move = (x, y, z) => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]);
  const persp = (fovDeg, asp, near, far) => { const f = 1 / Math.tan(fovDeg * Math.PI / 360), nf = 1 / (near - far);
    return new Float32Array([f / asp, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0]); };

  async function start(cv) {
    const gl = cv.getContext('webgl', { antialias: false, alpha: false, depth: false, powerPreference: 'low-power' });
    if (!gl) return;
    let d; try { d = await load(cv.dataset.src); } catch (e) { return; }   // the still photo stays
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(pr); gl.useProgram(pr);
    const attr = (name, data, size, type, norm) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      const l = gl.getAttribLocation(pr, name); gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, size, type, norm, 0, 0); };
    attr('q', d.q, 3, gl.SHORT, false); attr('it', d.it, 1, gl.UNSIGNED_BYTE, true);
    const U = n => gl.getUniformLocation(pr, n);
    gl.uniform3fv(U('o'), d.o); gl.uniform1f(U('sc'), d.sc); gl.uniform3fv(U('ink'), INK);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.clearColor(BG[0], BG[1], BG[2], 1);

    const fixed = cv.dataset.yaw !== undefined ? +cv.dataset.yaw : null;
    let drag = 0, dragging = false, lastX = 0, queued = false, visible = true, w = 0, h = 0;
    function size() {
      const dpr = Math.min(2, devicePixelRatio || 1); w = cv.clientWidth; h = cv.clientHeight;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); gl.viewport(0, 0, cv.width, cv.height);
      const k = Math.min(1, w / 1100);          // a smaller picture holds the same points: smaller and lighter dots keep the tone
      gl.uniform1f(U('size'), 1.6 * dpr * Math.max(0.7, Math.sqrt(k))); gl.uniform1f(U('fade'), Math.max(0.3, Math.pow(k, 1.1)));
      gl.uniformMatrix4fv(U('proj'), false, persp(d.fov, w / h, 0.3, 2000));
    }
    function draw() {
      queued = false; if (!visible || !w) return;
      const r = cv.getBoundingClientRect(), vh = innerHeight;
      const s = Math.max(-1, Math.min(1, (vh / 2 - (r.top + r.height / 2)) / vh));
      const yaw = fixed !== null ? fixed : (still ? 0 : s * 0.35) + drag;
      const c = Math.cos(yaw), si = Math.sin(yaw), R = d.rest;
      const px = d.pivot[0] + c * R[0] + si * R[2], py = d.pivot[1] + R[1], pz = d.pivot[2] - si * R[0] + c * R[2];
      gl.uniformMatrix4fv(U('view'), false, mul(rotX(d.pitch), mul(rotY(-yaw), move(-px, -py, -pz))));
      gl.clear(gl.COLOR_BUFFER_BIT); gl.drawArrays(gl.POINTS, 0, d.n);
      if (!cv.classList.contains('ready')) cv.classList.add('ready');
    }
    const ask = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
    size(); draw();
    addEventListener('scroll', ask, { passive: true });
    addEventListener('resize', () => { size(); ask(); });
    new IntersectionObserver(e => { visible = e[0].isIntersecting; if (visible) ask(); }).observe(cv);
    let moved = 0;
    cv.addEventListener('pointerdown', e => { dragging = true; lastX = e.clientX; moved = 0; });
    addEventListener('pointerup', () => { dragging = false; });
    // in the work list the scan sits inside a link: a drag turns the scene, only a plain click opens the work
    cv.addEventListener('click', e => { if (moved > 4) { e.preventDefault(); e.stopPropagation(); } }, true);
    (cv.closest('a') || cv).addEventListener('dragstart', e => { if (dragging) e.preventDefault(); });   // the link itself would start a drag
    addEventListener('pointercancel', () => { dragging = false; });
    addEventListener('pointermove', e => { if (!dragging) return; moved += Math.abs(e.clientX - lastX); drag += (e.clientX - lastX) * 0.004; lastX = e.clientX; ask(); });
  }

  const io = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { io.unobserve(e.target); start(e.target); } }, { rootMargin: '300px' });
  document.querySelectorAll('canvas.hero-scan').forEach(c => io.observe(c));
})();
