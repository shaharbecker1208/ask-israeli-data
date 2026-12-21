// Scroll behaviour for the home page story (app/ui/story.py).
// Streamlit re-renders this block on reruns, so everything is set up idempotently
// and the previous scroll listener is removed first.
// Streamlit may run this script before the story's HTML is in the page, so wait for it.
(function waitForStory(tries) {
  const root = document.querySelector(".story");
  if (!root) { if (tries > 0) setTimeout(() => waitForStory(tries - 1), 100); return; }
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Streamlit scrolls an inner element, not the window: find it.
  const scroller = (() => {
    for (let el = root.parentElement; el; el = el.parentElement) {
      const oy = getComputedStyle(el).overflowY;
      if ((oy === "auto" || oy === "scroll") && el.scrollHeight > el.clientHeight) return el;
    }
    return window;
  })();

  // ---- Count-ups ----
  const fmt = (v, dec) => v.toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  const countUp = (el) => {
    if (el.dataset.done) return;
    el.dataset.done = "1";
    const to = parseFloat(el.dataset.to), dec = +el.dataset.dec || 0, suffix = el.dataset.suffix || "";
    if (reduce) { el.textContent = fmt(to, dec) + suffix; return; }
    const start = performance.now(), dur = 1600;
    const tick = (now) => {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 4);
      el.textContent = fmt(to * eased, dec) + suffix;
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  // ---- Inline SVG: sent as a data attribute, because st.html strips SVG tags ----
  root.querySelectorAll("[data-svg]").forEach((el) => { if (!el.firstChild) el.innerHTML = el.dataset.svg; });

  // ---- Reveal on scroll ----
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.classList.add("in");
      e.target.querySelectorAll(".count").forEach(countUp);
      io.unobserve(e.target);
    }
  }, { threshold: 0.25 });
  root.querySelectorAll(".rv").forEach((el) => io.observe(el));

  // ---- Jump to the question box ----
  root.querySelectorAll("[data-jump]").forEach((btn) => btn.addEventListener("click", () => {
    const target = document.querySelector(".st-key-story_ask") || document.getElementById(btn.dataset.jump);
    if (target) target.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
  }));

  // ---- Pinned stations: a tall section whose screen stays put while you scroll ----
  // Scroll progress through the section picks a step (a year, a colour); each step
  // element carries what the ticker shows (data-val, data-year, data-name).
  const pinned = [...root.querySelectorAll(".scrolly")].map((sec) => ({
    sec, kind: sec.dataset.kind, steps: [...sec.querySelectorAll("[data-step]")], last: -1,
    val: sec.querySelector(".t-pct"), year: sec.querySelector(".t-year"), name: sec.querySelector(".t-name"),
    dots: [...sec.querySelectorAll(".dot[data-rank]")], path: sec.querySelector(".line path"),
    pts: () => [...sec.querySelectorAll(".line .pt")],  // inserted from data-svg, so look them up late
  }));
  const showStep = (s, idx) => {
    const step = s.steps[idx];
    s.steps.forEach((el, i) => { el.classList.toggle("on", i <= idx); el.classList.toggle("now", i === idx); });
    // Elements grouped under a step (China's years by phase) light up with it.
    s.sec.querySelectorAll("[data-at]").forEach((el) => {
      el.classList.toggle("on", +el.dataset.at <= idx); el.classList.toggle("now", +el.dataset.at === idx);
    });
    if (s.val && step.dataset.val) s.val.textContent = step.dataset.val;
    if (s.year && step.dataset.year) s.year.textContent = step.dataset.year;
    if (s.name && step.dataset.name) s.name.textContent = step.dataset.name;
    if (s.kind === "colors") s.dots.forEach((d) => d.classList.toggle("lit", +d.dataset.rank <= idx));
    if (s.kind === "line" && s.path) {
      s.path.style.strokeDashoffset = 1 - parseFloat(step.dataset.f);
      s.pts().forEach((c, i) => { c.classList.toggle("on", i <= idx); c.classList.toggle("now", i === idx); });
    }
  };
  const onScroll = () => {
    walkTrail();
    for (const s of pinned) {
      if (!s.steps.length) continue;
      const r = s.sec.getBoundingClientRect();
      const span = r.height - window.innerHeight;
      const p = Math.min(1, Math.max(0, -r.top / span));
      const idx = Math.min(s.steps.length - 1, Math.floor(p * s.steps.length));
      if (idx !== s.last) { s.last = idx; showStep(s, idx); }
    }
  };

  // ---- The trail: a marked path from the trailhead down through every station ----
  // It runs down the side margins and crosses the page in the empty space between
  // sections, so it never covers text. Scrolling "walks" it: the orange part grows
  // to the middle of the screen and a marker shows where you are.
  const NS = "http://www.w3.org/2000/svg";
  const svgEl = (name, attrs) => {
    const el = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
  };
  root.querySelectorAll(":scope > .trail").forEach((old) => old.remove());
  const trail = svgEl("svg", { class: "trail", "aria-hidden": "true" });
  const base = svgEl("path", { class: "trail-base" });
  const walked = svgEl("path", { class: "trail-walked" });
  const hiker = svgEl("g", { class: "trail-hiker" });
  hiker.append(svgEl("circle", { class: "halo", r: 15 }), svgEl("circle", { r: 7 }));
  trail.append(base, walked, hiker);
  root.prepend(trail);

  let samples = [], total = 0;
  const layoutTrail = () => {
    const W = root.clientWidth, H = root.scrollHeight;
    trail.setAttribute("viewBox", `0 0 ${W} ${H}`);
    trail.style.height = H + "px";
    const gutter = Math.max(W * 0.06, (W - 1120) / 2);
    const sides = [W - gutter / 2, gutter / 2];  // right first: Hebrew starts on the right
    const wobble = Math.min(gutter * 0.18, 16);
    const top0 = root.getBoundingClientRect().top;
    const sections = [...root.querySelectorAll(":scope > section")];
    const cue = root.querySelector(".cue span");

    // Start at the scroll cue at the bottom of the opening screen.
    const c = cue.getBoundingClientRect();
    const pts = [[c.left + c.width / 2, c.bottom - top0 + 8]];
    sections.slice(1).forEach((s, i) => {
      const r = s.getBoundingClientRect(), cs = getComputedStyle(s);
      const top = r.top - top0, bottom = r.bottom - top0;
      const padT = parseFloat(cs.paddingTop) || window.innerHeight * 0.12;
      const padB = parseFloat(cs.paddingBottom) || window.innerHeight * 0.12;
      const x = sides[i % 2];
      const y1 = top + Math.max(padT, 80) * 0.5, y2 = bottom - Math.max(padB, 80) * 0.5;
      for (let y = y1; y < y2; y += 150) pts.push([x + wobble * Math.sin(y / 210 + i), y]);
      pts.push([x, y2]);
    });

    // Smooth the corners: a quadratic curve through the midpoints of the polyline.
    let d = `M${pts[0][0]},${pts[0][1]}`;
    for (let i = 1; i + 1 < pts.length; i++) {
      const [x, y] = pts[i], [nx, ny] = pts[i + 1];
      d += ` Q${x},${y} ${(x + nx) / 2},${(y + ny) / 2}`;
    }
    d += ` L${pts[pts.length - 1][0]},${pts[pts.length - 1][1]}`;
    base.setAttribute("d", d);
    walked.setAttribute("d", d);

    total = walked.getTotalLength();
    walked.style.strokeDasharray = `${total} ${total}`;
    samples = [];
    for (let len = 0; len <= total; len += 12) samples.push([len, walked.getPointAtLength(len)]);
    walkTrail();
  };

  const walkTrail = () => {
    if (!samples.length) return;
    // Walk to the point level with 60% of the screen height.
    const target = window.innerHeight * 0.6 - root.getBoundingClientRect().top;
    let lo = 0, hi = samples.length - 1;
    while (lo < hi) {  // first sample at or below the target
      const mid = (lo + hi) >> 1;
      if (samples[mid][1].y >= target) hi = mid; else lo = mid + 1;
    }
    const [len, p] = samples[lo];
    walked.style.strokeDashoffset = total - len;
    hiker.setAttribute("transform", `translate(${p.x},${p.y})`);
  };

  // ---- Drag to scroll the tiles (mouse); touch scrolls natively ----
  root.querySelectorAll(".tiles").forEach((row) => {
    let down = false, x0 = 0, s0 = 0;
    row.addEventListener("mousedown", (e) => { down = true; x0 = e.pageX; s0 = row.scrollLeft; row.style.cursor = "grabbing"; row.style.scrollSnapType = "none"; });
    window.addEventListener("mouseup", () => { if (!down) return; down = false; row.style.cursor = ""; row.style.scrollSnapType = ""; });
    row.addEventListener("mousemove", (e) => { if (down) { e.preventDefault(); row.scrollLeft = s0 - (e.pageX - x0); } });
  });

  if (window.__storyScroll) window.__storyScroll.target.removeEventListener("scroll", window.__storyScroll.fn);
  scroller.addEventListener("scroll", onScroll, { passive: true });
  window.__storyScroll = { target: scroller, fn: onScroll };

  // Redraw the trail whenever the layout moves: resizes, late fonts, images.
  if (window.__storyResize) window.__storyResize.disconnect();
  window.__storyResize = new ResizeObserver(() => layoutTrail());
  window.__storyResize.observe(root);
  document.fonts.ready.then(layoutTrail);
  layoutTrail();
  onScroll();
})(100);
