/* ML-KEM: t = As + e in R_q^k. Each mote is one lattice point plus a small error. */
(function () {
  var canvas = document.querySelector("canvas.field");
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d", { alpha: true });
  if (!ctx) return;

  var V1X = 92;
  var V1Y = 16;
  var V2X = 22;
  var V2Y = 78;
  var ERR = 8;
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var points = [];
  var width = 0;
  var height = 0;
  var elapsed = 0;
  var last = 0;
  var frame = 0;

  function hash(i, j, salt) {
    var n = Math.imul(i + 97, 374761393) + Math.imul(j + 57, 668265263) + salt;
    n = (n ^ (n >>> 13)) >>> 0;
    return n / 4294967296;
  }

  function layout() {
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = Math.max(1, Math.floor(width * dpr));
    canvas.height = Math.max(1, Math.floor(height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var reach = Math.ceil(Math.hypot(width, height) / 70) + 2;
    var next = [];
    var ox = width * 0.5;
    var oy = height * 0.5;
    for (var i = -reach; i <= reach; i++) {
      for (var j = -reach; j <= reach; j++) {
        var x = ox + i * V1X + j * V2X;
        var y = oy + i * V1Y + j * V2Y;
        if (x < -96 || y < -96 || x > width + 96 || y > height + 96) continue;
        next.push({
          x: x,
          y: y,
          a: hash(i, j, 1) * 6.283185307179586,
          b: hash(i, j, 2) * 6.283185307179586,
          s: 0.3 + hash(i, j, 3) * 0.35,
          amp: 0.7 + hash(i, j, 4) * 0.5,
        });
      }
    }
    points = next;
  }

  function sample(mote) {
    return [
      Math.cos(mote.a + elapsed * mote.s) * ERR * mote.amp,
      Math.sin(mote.b + elapsed * mote.s * 0.73) * ERR * mote.amp * 0.72,
    ];
  }

  function draw() {
    ctx.clearRect(0, 0, width, height);
    var wash = ctx.createRadialGradient(
      width * 0.5,
      height * 0.4,
      0,
      width * 0.5,
      height * 0.4,
      Math.max(width, height) * 0.72
    );
    wash.addColorStop(0, "rgba(155, 183, 255, 0.028)");
    wash.addColorStop(0.5, "rgba(217, 249, 157, 0.011)");
    wash.addColorStop(1, "rgba(16, 18, 22, 0)");
    ctx.fillStyle = wash;
    ctx.fillRect(0, 0, width, height);

    ctx.beginPath();
    ctx.lineWidth = 1;
    ctx.strokeStyle = "rgba(155, 183, 255, 0.19)";
    for (var i = 0; i < points.length; i++) {
      var p = points[i];
      ctx.moveTo(p.x, p.y);
      ctx.lineTo(p.x + V1X, p.y + V1Y);
      ctx.moveTo(p.x, p.y);
      ctx.lineTo(p.x + V2X, p.y + V2Y);
    }
    ctx.stroke();

    ctx.beginPath();
    ctx.lineWidth = 1;
    ctx.strokeStyle = "rgba(217, 249, 157, 0.36)";
    for (var n = 0; n < points.length; n++) {
      var site = points[n];
      var err = sample(site);
      ctx.moveTo(site.x, site.y);
      ctx.lineTo(site.x + err[0], site.y + err[1]);
    }
    ctx.stroke();

    ctx.fillStyle = "rgba(217, 249, 157, 0.59)";
    ctx.beginPath();
    for (var k = 0; k < points.length; k++) {
      var mote = points[k];
      var offset = sample(mote);
      ctx.moveTo(mote.x + offset[0] + 1.35, mote.y + offset[1]);
      ctx.arc(mote.x + offset[0], mote.y + offset[1], 1.35, 0, 6.283185307179586);
    }
    ctx.fill();
  }

  function loop(now) {
    if (reduce.matches || document.hidden) {
      frame = 0;
      return;
    }
    if (last) elapsed += Math.min(0.05, (now - last) / 1000);
    last = now;
    draw();
    frame = window.requestAnimationFrame(loop);
  }

  function start() {
    if (frame || reduce.matches) return;
    last = 0;
    frame = window.requestAnimationFrame(loop);
  }

  layout();
  draw();
  start();
  window.addEventListener("resize", function () {
    layout();
    draw();
  });
  document.addEventListener("visibilitychange", start);
  if (reduce.addEventListener) {
    reduce.addEventListener("change", function () {
      if (reduce.matches) {
        if (frame) window.cancelAnimationFrame(frame);
        frame = 0;
        elapsed = 0;
        draw();
      } else {
        start();
      }
    });
  }
})();
