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
  root.querySelectorAll(".dots .dot").forEach((d, i) => d.style.setProperty("--i", i));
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

  // ---- Pinned China chart: scroll progress picks the year ----
  const scrolly = root.querySelector(".scrolly");
  const cols = scrolly ? [...scrolly.querySelectorAll(".col")] : [];
  const pct = scrolly && scrolly.querySelector(".t-pct");
  const year = scrolly && scrolly.querySelector(".t-year");
  let last = -1;
  const onScroll = () => {
    if (!scrolly) return;
    const r = scrolly.getBoundingClientRect();
    const span = r.height - window.innerHeight;
    const p = Math.min(1, Math.max(0, -r.top / span));
    const idx = Math.min(cols.length - 1, Math.floor(p * cols.length));
    if (idx === last) return;
    last = idx;
    cols.forEach((c, i) => { c.classList.toggle("on", i <= idx); c.classList.toggle("now", i === idx); });
    pct.textContent = cols[idx].dataset.pct + "%";
    year.textContent = cols[idx].dataset.year;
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
  onScroll();
})(100);
