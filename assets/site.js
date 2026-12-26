// GrabLine website. Every link works without this file: scripts/build_site.py
// writes the current download addresses into the page when it is published.
"use strict";

const $ = (id) => document.getElementById(id);
const NAMES = { windows: "Windows", mac: "macOS", linux: "Linux", android: "Android" };
const calm = matchMedia("(prefers-reduced-motion: reduce)");

// One broken part must not take the others down with it.
for (const start of [downloads, whereAmI, grip, linesDemo, tour, destination]) {
  try {
    start();
  } catch (error) {
    console.error(start.name, error);
  }
}

/* ---------- Which file fits this visitor ---------- */

function detectOS() {
  const ua = navigator.userAgent;
  if (/android/i.test(ua)) return "android";
  // iPads report themselves as Macs, but Macs have no touch screen.
  if (/iphone|ipad|ipod/i.test(ua) || (/mac/i.test(ua) && navigator.maxTouchPoints > 1)) return "ios";
  if (/cros/i.test(ua)) return null; // ChromeOS: let people choose
  if (/windows/i.test(ua)) return "windows";
  if (/mac/i.test(ua)) return "mac";
  if (/linux|x11/i.test(ua)) return "linux";
  return null;
}

// The list works like the one in the app: tabs filter it, and a row says what happened to it.
function downloads() {
  const tabs = [...$("osTabs").children];
  const items = [...document.querySelectorAll("#files [data-os], #notes [data-os]")];
  const show = (os) => {
    for (const t of tabs) {
      t.setAttribute("aria-pressed", t.dataset.show === os);
      if (t.dataset.show === os) t.parentElement.scrollTo({ left: t.offsetLeft - t.parentElement.offsetLeft - 48 });
    }
    for (const el of items) el.hidden = os !== "all" && el.dataset.os !== os;
  };
  for (const t of tabs) t.addEventListener("click", () => show(t.dataset.show));
  const started = (link) => {
    // Without a direct address the link opens the release page instead.
    if (!link?.href.includes("/releases/download/")) return;
    const row = link.closest("li");
    const note = row.querySelector(".file span");
    note.className = "state";
    note.textContent = "Sent to your browser";
    $("filesLive").textContent = row.querySelector("b").textContent + " sent to your browser";
  };
  $("files").addEventListener("click", (e) => started(e.target.closest("a.btn")));

  const os = detectOS();
  if (os === "ios") {
    $("heroLabel").textContent = "See the downloads";
    $("heroReq").textContent = "There is no iPhone or iPad app yet. Open this page on a computer or an Android phone.";
    return;
  }
  if (!os) return;
  show(os);
  const hero = $("heroDownload");
  const main = document.querySelector(`#files [data-os="${os}"] a`);
  let row = main.closest("li");
  $("heroLabel").textContent = "Download for " + NAMES[os];
  $("heroReq").textContent = "Free and open source. " + row.querySelector(".fits").textContent + ".";
  hero.href = main.href;
  hero.addEventListener("click", () => {
    if (hero.href.includes("/releases/download/")) show(os);
    started(row.querySelector("a"));
  });
  if (os === "android") {
    pickApk((better) => {
      main.classList.remove("btn-main");
      better.classList.add("btn-main");
      row = better.closest("li");
      row.parentElement.prepend(row);
      hero.href = better.href;
    });
  }
}

// Browsers say which processor a phone has, or nothing at all: most are arm64,
// which is what the main button already points to.
async function pickApk(use) {
  const facts = navigator.userAgentData;
  let major = Number((/android (\d+)/i.exec(navigator.userAgent) || [])[1]) || null;
  let kind = null;
  if (facts && facts.getHighEntropyValues) {
    try {
      const v = await facts.getHighEntropyValues(["architecture", "bitness", "platformVersion"]);
      if (v.architecture === "arm") kind = v.bitness === "32" ? "android-arm32" : null;
      if (v.architecture === "x86") kind = v.bitness === "64" ? "android-x86" : "android-universal";
      major = parseInt(v.platformVersion, 10) || major; // Chrome freezes the version in its user agent
    } catch {
      /* keep what the user agent said */
    }
  }
  const better = kind && document.querySelector(`#files [data-asset="${kind}"]`);
  if (better) use(better);
  if (major && major < 8) {
    $("heroReq").textContent = `This phone runs Android ${major}. GrabLine needs Android 8 or later.`;
  }
}

/* ---------- The sidebar marks the part of the page you are in ---------- */

function whereAmI() {
  const links = [...$("nav").children];
  const sections = [...document.querySelectorAll("main > section")];
  const owner = new Map(); // sections without a link of their own belong to the one before
  let current = null;
  for (const el of sections) {
    current = links.find((a) => a.hash === "#" + el.id) || current;
    owner.set(el, current);
  }
  let queued = 0;
  const mark = () => {
    queued = 0;
    const edge = innerHeight * 0.4;
    let link = owner.get(sections.filter((el) => el.getBoundingClientRect().top <= edge).pop()) || null;
    // The last section may be too short to reach the line.
    if (scrollY + innerHeight >= document.documentElement.scrollHeight - 4) link = links.at(-1);
    for (const a of links) {
      if (a === link) a.setAttribute("aria-current", "true");
      else a.removeAttribute("aria-current");
    }
  };
  const later = () => (queued ||= requestAnimationFrame(mark));
  addEventListener("scroll", later, { passive: true });
  addEventListener("resize", later);
  mark();
}

/* ---------- Pull the line to download (mouse only) ---------- */

function grip() {
  const area = $("grip");
  const art = area.querySelector("svg");
  const line = $("pull");
  const label = $("heroLabel");
  let rest = "";
  const FAR = 110; // pixels to pull before letting go counts
  let from = null;
  let far = false;
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return;
  area.classList.add("live");

  const end = (go) => {
    if (from === null) return;
    from = null;
    line.classList.remove("held");
    line.style.transform = "";
    label.textContent = rest;
    if (go && far) $("heroDownload").click();
    far = false;
  };
  art.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.pointerType !== "mouse") return;
    e.preventDefault();
    art.setPointerCapture(e.pointerId);
    from = e.clientY;
    rest = label.textContent;
    line.classList.add("held");
  });
  art.addEventListener("pointermove", (e) => {
    if (from === null) return;
    const pulled = Math.max(0, e.clientY - from);
    // The line resists more the further it goes.
    const give = 190 * (1 - Math.exp(-pulled / 190));
    line.style.transform = `translateY(${(give * 960) / art.clientHeight}px)`;
    far = pulled > FAR;
    label.textContent = far ? "Let go to download" : rest;
  });
  art.addEventListener("pointerup", () => end(true));
  art.addEventListener("pointercancel", () => end(false));
}

/* ---------- One file, many lines ---------- */

function linesDemo() {
  const canvas = $("lines");
  const ctx = canvas.getContext("2d");
  const range = $("demoRange");
  const button = $("demoBtn");
  const CELLS = 480;
  let done, workers, phase, visible, raf, last, sag, flow;
  let width = 0, height = 0;
  let ink = {};
  const readInk = () => {
    const css = getComputedStyle(document.documentElement);
    for (const name of ["track", "accent", "accent-text", "text", "control"]) ink[name] = css.getPropertyValue("--" + name);
  };

  const total = () => done.reduce((sum, v) => sum + v, 0);
  const percent = () => Math.floor((total() / CELLS) * 100);

  // Give a line the first gap in its own stretch of the file, or, like the app,
  // the second half of the largest stretch another line still has to do.
  function assign(count) {
    workers = [];
    for (let i = 0; i < count; i++) {
      workers.push({
        at: Math.floor((i * CELLS) / count),
        end: Math.floor(((i + 1) * CELLS) / count),
        pace: 0.7 + ((i * 37) % 11) / 16, // servers never feed every line equally
        x: null,
      });
    }
  }
  function next(w) {
    while (w.at < w.end && done[w.at] >= 1) w.at++;
    if (w.at < w.end) return true;
    let slow = null;
    for (const o of workers) if (o !== w && o.end - o.at > 6 && (!slow || o.end - o.at > slow.end - slow.at)) slow = o;
    if (!slow) return false;
    const middle = Math.floor((slow.at + slow.end) / 2);
    w.at = middle;
    w.end = slow.end;
    slow.end = middle;
    return next(w);
  }

  function say(text, aloud) {
    $("demoText").textContent = text;
    if (aloud) $("demoLive").textContent = text;
  }
  function set(to) {
    phase = to;
    $("demoText").dataset.state = { run: "on", cut: "off", end: "done" }[to];
    const pct = percent();
    $("demoPct").textContent = pct + "%";
    if (to === "run") say("Downloading");
    if (to === "cut") say(`Connection lost. ${pct}% is already safe on your disk.`, true);
    if (to === "end") say("Finished. One complete file.", true);
    button.textContent = { run: "Pull the plug", cut: "Plug it back in", end: "Download it again" }[to];
    wake();
  }
  function restart() {
    done = new Float32Array(CELLS);
    assign(Number(range.value));
    set("run");
  }

  function step(dt) {
    sag += ((phase === "cut" ? 1 : 0) - sag) * Math.min(1, dt * 7);
    if (phase !== "run") return;
    flow += dt;
    const speed = Math.min(74, 14 + workers.length * 5.2); // cells a second, shared
    const share = speed / workers.length;
    for (const w of workers) {
      let left = share * w.pace * dt;
      while (left > 0 && next(w)) {
        const use = Math.min(left, 1 - done[w.at]);
        done[w.at] += use;
        left -= use;
        if (done[w.at] > 0.999) done[w.at] = 1;
        else break;
      }
      w.idle = left > 0 && !next(w);
    }
    $("demoPct").textContent = percent() + "%";
    if (total() >= CELLS - 0.001) set("end");
  }

  function draw() {
    ctx.clearRect(0, 0, width, height);
    const top = height * 0.2;
    const barH = Math.max(34, height * 0.12);
    const barY = height - barH - 2;
    const middle = width / 2;
    const thick = Math.max(12, Math.min(20, width / 60));

    // The file
    ctx.fillStyle = ink.track;
    ctx.beginPath();
    ctx.roundRect(0, barY, width, barH, 6);
    ctx.fill();
    ctx.save();
    ctx.clip();
    ctx.fillStyle = ink.accent;
    const cell = width / CELLS;
    for (let i = 0; i < CELLS; ) {
      if (!done[i]) { i++; continue; }
      let j = i;
      while (j < CELLS && done[j] >= 1) j++;
      const stop = j < CELLS && done[j] > 0 ? j + done[j] : j;
      ctx.fillRect(i * cell, barY, (stop - i) * cell + 0.6, barH);
      i = Math.max(j, i) + 1;
    }
    ctx.restore();

    // The lines: from the one at the top down to where each is writing
    if (phase !== "end") {
      const thin = Math.max(1.6, Math.min(6, 40 / workers.length));
      ctx.lineCap = "round";
      ctx.lineWidth = thin;
      workers.forEach((w, i) => {
        if (w.idle) return;
        const goal = Math.min(CELLS, w.at + (done[w.at] || 0)) * cell;
        w.x = w.x === null || calm.matches ? goal : w.x + (goal - w.x) * 0.22;
        const start = middle + ((i + 0.5) / workers.length - 0.5) * (thick - 2);
        // When the plug is out the ends spring back up and hang.
        const y = barY - 3 - sag * height * (0.3 + ((i * 29) % 13) / 60);
        const x = w.x + (middle - w.x) * sag * 0.55;
        ctx.strokeStyle = sag > 0.5 ? ink.control : ink.text;
        ctx.beginPath();
        ctx.moveTo(start, top);
        ctx.bezierCurveTo(start, top + (y - top) * 0.62, x, top + (y - top) * 0.35, x, y);
        ctx.stroke();
        if (phase === "run" && !calm.matches) {
          ctx.strokeStyle = ink.accent;
          ctx.lineWidth = thin * 0.62;
          ctx.setLineDash([12, 46]);
          ctx.lineDashOffset = -flow * 150 * w.pace - i * 17;
          ctx.stroke();
          ctx.setLineDash([]);
          ctx.lineWidth = thin;
        }
      });
    }
    ctx.fillStyle = sag > 0.5 && phase !== "end" ? ink.control : ink.text;
    ctx.beginPath();
    ctx.roundRect(middle - thick / 2, 0, thick, top + 6, thick / 2);
    ctx.fill();
  }

  function frame(now) {
    raf = 0;
    const dt = Math.min(0.05, (now - last) / 1000 || 0);
    last = now;
    step(dt);
    draw();
    const settling = Math.abs(sag - (phase === "cut" ? 1 : 0)) > 0.002;
    if (visible && (phase === "run" || settling)) raf = requestAnimationFrame(frame);
  }
  function wake() {
    if (raf || !visible) return;
    last = performance.now();
    raf = requestAnimationFrame(frame);
  }

  button.addEventListener("click", () => {
    if (phase === "run") set("cut");
    else if (phase === "cut") set("run");
    else restart();
  });
  range.addEventListener("input", () => {
    $("demoCount").textContent = range.value;
    if (phase === "end") restart();
    else { assign(Number(range.value)); wake(); }
  });
  new ResizeObserver(() => {
    const scale = Math.min(2, devicePixelRatio || 1);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    workers.forEach((w) => (w.x = null));
    draw();
  }).observe(canvas);
  new IntersectionObserver(
    ([entry]) => {
      visible = entry.isIntersecting;
      if (visible) wake();
    },
    { threshold: 0.35 }
  ).observe(canvas);

  readInk();
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    readInk();
    draw();
  });
  sag = flow = raf = 0;
  range.value = 8; // browsers restore old values on reload
  restart();
}

/* ---------- Tabs ---------- */

function tour() {
  const tabs = [...document.querySelectorAll("[role=tab]")];
  const list = tabs[0].parentElement;
  const show = (tab, focus) => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", on);
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).classList.toggle("on", on);
    }
    if (focus) tab.focus();
    // Keep the chosen tab in view on narrow screens without moving the page.
    list.scrollTo({ left: tab.offsetLeft - 24, behavior: calm.matches ? "auto" : "smooth" });
  };
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => show(tab));
    tab.addEventListener("keydown", (e) => {
      const to = {
        ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1,
      }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      show(tabs[(to + tabs.length) % tabs.length], true);
    });
  });
}

/* ---------- This phone or the PC ---------- */

function destination() {
  const text = {
    pc: "The PC downloads it. You can watch, pause or retry it from the phone.",
    phone: "The phone downloads it. The PC can stay off.",
  };
  const apply = () => {
    const where = $("where").querySelector("input:checked").value;
    $("stage").dataset.where = where;
    $("whereText").textContent = text[where];
  };
  $("where").addEventListener("change", apply);
  apply();
}
