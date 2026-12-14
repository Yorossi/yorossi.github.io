// 代码块：语言标签 + 复制按钮
(function () {
  var blocks = document.querySelectorAll('.prose div.highlight, .prose pre');
  blocks.forEach(function (el) {
    var pre = el.tagName === 'PRE' ? el : el.querySelector('pre');
    if (!pre || el.closest('.code-block')) return;
    var wrap = document.createElement('div');
    wrap.className = 'code-block';
    el.parentNode.insertBefore(wrap, el);
    var bar = document.createElement('div');
    bar.className = 'code-bar';
    var lang = el.getAttribute('data-lang') || '';
    if (!lang) {
      var code = pre.querySelector('code');
      var m = (((code && code.className) || '')).match(/language-([\w+-]+)/);
      if (m) lang = m[1];
    }
    var label = document.createElement('span');
    label.className = 'code-lang';
    label.textContent = lang || 'text';
    bar.appendChild(label);
    if (navigator.clipboard) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'code-copy';
      btn.textContent = '复制';
      btn.setAttribute('aria-label', '复制代码');
      btn.addEventListener('click', function () {
        navigator.clipboard.writeText(pre.innerText.replace(/\n$/, '')).then(function () {
          btn.textContent = '已复制';
          setTimeout(function () { btn.textContent = '复制'; }, 1600);
        });
      });
      bar.appendChild(btn);
    }
    wrap.appendChild(bar);
    wrap.appendChild(el);
  });

  // 宽表格在窄屏下可横向滚动
  document.querySelectorAll('.prose table').forEach(function (t) {
    var w = document.createElement('div');
    w.className = 'table-wrap';
    t.parentNode.insertBefore(w, t);
    w.appendChild(t);
  });
})();

// 顶栏：滚动后加上分隔线与轻微背景
(function () {
  var header = document.getElementById('site-header');
  if (!header) return;
  var ticking = false;
  function update() {
    header.classList.toggle('is-scrolled', window.scrollY > 8);
    ticking = false;
  }
  window.addEventListener('scroll', function () {
    if (!ticking) { ticking = true; requestAnimationFrame(update); }
  }, { passive: true });
  update();
})();

// 首页动画：缓慢流动的分层节点网格（模型内部 / 关系网络的意象）
(function () {
  var canvas = document.getElementById('hero-canvas');
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext('2d');
  var toggle = document.getElementById('visual-toggle');
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var W = 0, H = 0, dpr = 1;
  var layers = [];
  var signals = [];
  var t = 0, last = 0, raf = null;
  var running = false, userPaused = false, visible = true;
  var pointer = { x: -9999, y: -9999, active: false };

  function rand(seed) { var x = Math.sin(seed * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }

  function build() {
    layers = [];
    var spacing = Math.max(46, Math.min(72, W / 18));
    var defs = [
      { alpha: 0.55, speed: 5.0, size: 2.2, drift: 5 },
      { alpha: 0.8, speed: 8.0, size: 2.8, drift: 7 },
      { alpha: 1.0, speed: 12.0, size: 3.4, drift: 9 }
    ];
    defs.forEach(function (d, li) {
      var cols = Math.ceil(W / spacing) + 3;
      var rows = Math.ceil(H / spacing) + 3;
      var nodes = [];
      for (var r = 0; r < rows; r++) {
        for (var c = 0; c < cols; c++) {
          var k = li * 1000 + r * 50 + c;
          nodes.push({
            c: c, r: r,
            ox: (rand(k) - 0.5) * spacing * 0.35,
            oy: (rand(k + 7) - 0.5) * spacing * 0.35,
            ph: rand(k + 13) * Math.PI * 2,
            hub: rand(k + 29) > 0.93
          });
        }
      }
      layers.push({ d: d, cols: cols, rows: rows, nodes: nodes, spacing: spacing, li: li });
    });
    signals = [];
  }

  function resize() {
    var rect = canvas.getBoundingClientRect();
    W = Math.max(1, rect.width); H = Math.max(1, rect.height);
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    build();
    draw();
  }

  function pos(L, n) {
    var s = L.spacing;
    var shift = (t * L.d.speed) % s;
    var x = (n.c - 1.5) * s + shift + L.li * s * 0.33 + n.ox + Math.sin(t * 0.35 + n.ph) * L.d.drift;
    var y = (n.r - 1.5) * s + L.li * s * 0.2 + n.oy + Math.cos(t * 0.28 + n.ph * 1.3) * L.d.drift;
    if (pointer.active) {
      var dx = x - pointer.x, dy = y - pointer.y;
      var dist = Math.sqrt(dx * dx + dy * dy);
      if (dist < 140 && dist > 0.01) {
        var f = (1 - dist / 140) * 10 * (L.li + 1) / 3;
        x += dx / dist * f; y += dy / dist * f;
      }
    }
    return [x, y];
  }

  function draw() {
    ctx.clearRect(0, 0, W, H);
    // 背景：柔和的浅蓝渐变
    var g = ctx.createLinearGradient(0, 0, W, H);
    g.addColorStop(0, '#f4f8fc');
    g.addColorStop(0.55, '#eaf3fb');
    g.addColorStop(1, '#f6f5f0');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    var cache = [];
    layers.forEach(function (L) {
      var P = L.nodes.map(function (n) { return pos(L, n); });
      cache.push(P);
      var a = L.d.alpha;
      // 网格边
      ctx.lineWidth = 1;
      ctx.strokeStyle = 'rgba(74, 140, 200,' + (0.16 * a).toFixed(3) + ')';
      ctx.beginPath();
      for (var i = 0; i < L.nodes.length; i++) {
        var n = L.nodes[i];
        var right = n.c + 1 < L.cols ? i + 1 : -1;
        var down = n.r + 1 < L.rows ? i + L.cols : -1;
        if (right >= 0 && L.nodes[right].r === n.r) { ctx.moveTo(P[i][0], P[i][1]); ctx.lineTo(P[right][0], P[right][1]); }
        if (down >= 0) { ctx.moveTo(P[i][0], P[i][1]); ctx.lineTo(P[down][0], P[down][1]); }
      }
      ctx.stroke();
    });

    // 层与层之间的连接：暗示“跨层”的关系
    for (var li = 0; li < layers.length - 1; li++) {
      var A = layers[li], B = layers[li + 1];
      ctx.strokeStyle = 'rgba(47, 111, 176, 0.13)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (var j = 0; j < A.nodes.length; j++) {
        if (!A.nodes[j].hub) continue;
        var pa = cache[li][j];
        var best = -1, bd = 1e9;
        for (var m = 0; m < B.nodes.length; m++) {
          var pb = cache[li + 1][m];
          var dd = (pa[0] - pb[0]) * (pa[0] - pb[0]) + (pa[1] - pb[1]) * (pa[1] - pb[1]);
          if (dd < bd) { bd = dd; best = m; }
        }
        if (best >= 0) { ctx.moveTo(pa[0], pa[1]); ctx.lineTo(cache[li + 1][best][0], cache[li + 1][best][1]); }
      }
      ctx.stroke();
    }

    // 节点
    layers.forEach(function (L, li) {
      var P = cache[li];
      var a = L.d.alpha;
      for (var i = 0; i < L.nodes.length; i++) {
        var n = L.nodes[i];
        var x = P[i][0], y = P[i][1];
        if (x < -10 || x > W + 10 || y < -10 || y > H + 10) continue;
        var pulse = 0.5 + 0.5 * Math.sin(t * 0.8 + n.ph);
        if (n.hub) {
          var R = L.d.size * 2.4 + pulse * 1.2;
          ctx.beginPath(); ctx.arc(x, y, R + 5, 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(127, 184, 234,' + (0.18 * a).toFixed(3) + ')'; ctx.fill();
          ctx.beginPath(); ctx.arc(x, y, R, 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(169, 211, 245,' + (0.95 * a).toFixed(3) + ')'; ctx.fill();
          ctx.lineWidth = 1.2; ctx.strokeStyle = 'rgba(27, 95, 158,' + (0.75 * a).toFixed(3) + ')'; ctx.stroke();
        } else {
          ctx.beginPath(); ctx.arc(x, y, L.d.size, 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(250, 252, 254,' + (0.9 * a).toFixed(3) + ')'; ctx.fill();
          ctx.lineWidth = 1.1; ctx.strokeStyle = 'rgba(47, 111, 176,' + (0.55 * a).toFixed(3) + ')'; ctx.stroke();
        }
      }
    });

    // 沿边传递的“信号”
    signals.forEach(function (sg) {
      var L = layers[sg.layer];
      var P = cache[sg.layer];
      if (!P[sg.a] || !P[sg.b]) return;
      var pa = P[sg.a], pb = P[sg.b];
      var e = sg.p < 0.5 ? 2 * sg.p * sg.p : 1 - Math.pow(-2 * sg.p + 2, 2) / 2;
      var x = pa[0] + (pb[0] - pa[0]) * e, y = pa[1] + (pb[1] - pa[1]) * e;
      ctx.strokeStyle = 'rgba(27, 95, 158, 0.35)';
      ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(x, y); ctx.stroke();
      ctx.beginPath(); ctx.arc(x, y, 3.2, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(27, 95, 158, 0.85)'; ctx.fill();
    });
  }

  var spawnTimer = 0;
  function spawn() {
    var li = 1 + Math.floor(Math.random() * 2);
    var L = layers[li];
    var i = Math.floor(Math.random() * L.nodes.length);
    var n = L.nodes[i];
    var opts = [];
    if (n.c + 1 < L.cols) opts.push(i + 1);
    if (n.r + 1 < L.rows) opts.push(i + L.cols);
    if (!opts.length) return;
    signals.push({ layer: li, a: i, b: opts[Math.floor(Math.random() * opts.length)], p: 0 });
    if (signals.length > 5) signals.shift();
  }

  function frame(now) {
    if (!running) return;
    var dt = last ? Math.min(0.05, (now - last) / 1000) : 0.016;
    last = now;
    t += dt;
    spawnTimer += dt;
    if (spawnTimer > 1.4) { spawnTimer = 0; spawn(); }
    signals.forEach(function (s) { s.p += dt * 0.55; });
    signals = signals.filter(function (s) { return s.p < 1; });
    draw();
    raf = requestAnimationFrame(frame);
  }

  function setToggleUI() {
    if (!toggle) return;
    var paused = !running;
    toggle.setAttribute('aria-pressed', paused ? 'true' : 'false');
    toggle.setAttribute('aria-label', paused ? '播放动画' : '暂停动画');
    toggle.setAttribute('title', paused ? '播放动画' : '暂停动画');
    toggle.classList.toggle('is-paused', paused);
  }

  function start() {
    if (running || reduce || userPaused || !visible || document.hidden) return;
    running = true; last = 0;
    raf = requestAnimationFrame(frame);
    setToggleUI();
  }
  function stop() {
    running = false;
    if (raf) cancelAnimationFrame(raf);
    raf = null;
    setToggleUI();
  }

  if (toggle) {
    if (reduce) {
      toggle.hidden = true;
    } else {
      toggle.addEventListener('click', function () {
        if (running) { userPaused = true; stop(); }
        else { userPaused = false; start(); }
      });
    }
  }

  canvas.addEventListener('pointermove', function (ev) {
    var rect = canvas.getBoundingClientRect();
    pointer.x = ev.clientX - rect.left; pointer.y = ev.clientY - rect.top; pointer.active = true;
    if (!running) draw();
  });
  canvas.addEventListener('pointerleave', function () { pointer.active = false; if (!running) draw(); });

  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      visible = entries[0].isIntersecting;
      if (visible) start(); else stop();
    }, { threshold: 0.05 }).observe(canvas);
  }
  document.addEventListener('visibilitychange', function () { if (document.hidden) stop(); else start(); });
  window.addEventListener('resize', resize);
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    var onChange = function () { reduce = mq.matches; if (toggle) toggle.hidden = reduce; if (reduce) stop(); else start(); };
    if (mq.addEventListener) mq.addEventListener('change', onChange);
  }

  resize();
  t = 3.0; // 初始相位，避免所有节点对齐
  draw();
  start();
})();
