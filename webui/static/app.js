// KYRON's dashboard: sign in, talk to EREN, and move between the workspaces.
// It talks only to the server it came from. Whatever arrives is shown as text and never becomes code.
"use strict";

{ // so that no name here replaces one of the browser
const KEY = "kyron-key"; // where this tab keeps the key of the session; it ends with the tab or with KYRON
const LIMIT = 2000; // characters of a message, as EREN counts them
const PAUSES = [1, 2, 5, 10]; // seconds before the next try, when KYRON does not answer
const CORE = {idle: "Ready", processing: "Working", stopped: "Stopped"};
const MODEL = {
  not_connected: "Not connected", preparing: "Preparing", available: "Available", ready: "Ready",
  unavailable: "Unavailable",
};
const SESSION_ENDED = "Session ended. Press Enter in KYRON's window for a new link.";
const STOPPED = "KYRON was stopped. Start it again and use the new link.";
const LOST = "No connection to KYRON. Trying again ...";
const TOO_MANY = "Too many KYRON tabs are open. Please close some.";

const LOOK = {Ready: "ready", Working: "working", Stopped: "stopped"}; // of EREN's core; anything else is "unknown"
const PLACES = ["home", "create", "develop", "record", "learn", "projects", "system"]; // also the keys 1 to 7
const TABS = ["galaxy", "notes", "flashcards"];

const part = name => document.getElementById(name);
const pause = seconds => new Promise(done => setTimeout(done, seconds * 1000));

let key = null;
let session = 0; // grows with every sign-in, so that whatever belongs to an earlier one ends
let shown = 0; // the number of the last event on the page
let run = null; // the key of the run whose conversation is on the page
let sending = false;
let place = "home";
let left_at = null; // where the keyboard was in Create before the conversation took its place
let frame = 0;

async function ask(what, content) {
  const headers = {"Content-Type": "application/json"};
  if (key !== null) headers["X-KYRON-Key"] = key;
  const reply = await fetch("/api/" + what, {
    method: "POST", headers, body: JSON.stringify(content), cache: "no-store", credentials: "omit", redirect: "error",
  });
  return {status: reply.status, data: await reply.json()};
}

function say(text) {
  part("note").textContent = text;
}

function unsay(...texts) {
  if (texts.includes(part("note").textContent)) say("");
}

function core(name) {
  const look = LOOK[name] || "unknown";
  part("core").querySelector("b").textContent = part("system-core").textContent = name;
  part("state").textContent = look === "unknown" ? "Not connected" : name;
  if (document.body.dataset.core === look) return;
  document.body.dataset.core = look;
  draw();
}

function allow(yes) {
  part("text").disabled = !yes;
  part("send").disabled = !yes || sending;
}

function end(text, name = "Unknown") {
  session += 1;
  key = null;
  sessionStorage.removeItem(KEY);
  core(name);
  allow(false);
  say(text);
}

async function begin() {
  const code = location.hash.startsWith("#/") ? "" : location.hash.slice(1);
  if (code) history.replaceState(null, "", location.pathname); // the code leaves the address line before it is used
  const mine = ++session;
  key = code ? null : sessionStorage.getItem(KEY);
  core("Unknown");
  allow(false); // nothing is sent before it is clear with which session
  if (code) {
    let reply;
    try {
      reply = await ask("sign-in", {code});
    } catch {
      if (mine === session) end("No connection to KYRON. Press Enter in KYRON's window for a new link.");
      return;
    }
    if (mine !== session) return;
    if (reply.status !== 200) {
      end("This link no longer works. Press Enter in KYRON's window for a new one.");
      return;
    }
    key = reply.data.key;
    sessionStorage.setItem(KEY, key);
  }
  if (key === null) {
    end("Not signed in. Press Enter in KYRON's window for a new link.");
    return;
  }
  if (key !== run) { // another run of KYRON: its conversation begins again, and so do its numbers
    part("talk").replaceChildren();
    shown = 0;
    run = key;
  }
  say("");
  await follow(mine);
}

async function follow(mine) {
  let after = 0;
  let failed = 0;
  let first = true;
  while (mine === session) {
    let reply = null;
    try {
      reply = await ask("updates", {after});
    } catch {
      // KYRON does not answer; the next lines wait and try again
    }
    if (mine !== session) return;
    if (reply === null) {
      after = 0; // then the next answer comes at once, not with the next news
      core("Unknown");
      allow(false);
      say(LOST);
      await pause(PAUSES[Math.min(failed, PAUSES.length - 1)]);
      failed += 1;
    } else if (reply.status === 200) {
      failed = 0;
      unsay(LOST, TOO_MANY);
      after = reply.data.latest;
      show(reply.data, first);
      if (reply.data.closing || reply.data.state === "stopped") {
        end(STOPPED, "Stopped");
        return;
      }
      allow(true);
      if (first) part("text").focus();
      first = false;
    } else if (reply.status === 401) {
      end(SESSION_ENDED);
      return;
    } else {
      say(reply.status === 503 ? TOO_MANY : "KYRON could not handle this.");
      await pause(reply.status === 503 ? 2 : 5);
    }
  }
}

function show(updates, known) { // known: the conversation so far, which is no news
  core(CORE[updates.state] || "Unknown");
  const model = updates.model;
  part("model").querySelector("b").textContent = part("system-model").textContent =
    (MODEL[model.state] || MODEL.unavailable) + (model.problem ? " (" + model.problem + ")" : "");
  if (updates.missed) say("Older messages are no longer shown.");
  const page = part("talk");
  const atEnd = page.scrollHeight - page.scrollTop - page.clientHeight < 80;
  for (const event of updates.events) {
    if (event.number <= shown) continue;
    shown = event.number;
    const line = document.createElement("li");
    const who = document.createElement("b");
    const words = document.createElement("span");
    line.className = event.kind === "message" ? "message" : "answer";
    who.textContent = event.kind === "message" ? "You" : "EREN";
    words.textContent = event.text;
    line.append(who, words);
    page.append(line);
    if (line.className === "answer" && !known) announce();
  }
  if (atEnd) page.scrollTop = page.scrollHeight;
}

async function send() {
  const field = part("text");
  const text = field.value;
  if (sending || field.disabled || !text.trim()) return;
  if ([...text.trim()].length > LIMIT) {
    say("A message can have at most 2,000 characters.");
    return;
  }
  const mine = session;
  const from = place;
  sending = true;
  part("send").disabled = true;
  say("");
  let reply = null;
  try {
    reply = await ask("message", {text});
  } catch {
    // told below; sending it again by itself could give EREN the same command twice
  }
  sending = false;
  if (mine !== session) return;
  part("send").disabled = field.disabled;
  if (reply === null) say("It is unknown whether EREN received your message. It was not sent again.");
  else if (reply.status === 200) {
    if (field.value === text) field.value = "";
    if (place === from) unfold(true); // not over a workspace that was chosen meanwhile
  } else if (reply.status === 401) end(SESSION_ENDED);
  else say(reply.status === 500 ? "KYRON could not handle this." : reply.data.error);
}

part("form").addEventListener("submit", event => {
  event.preventDefault();
  send();
});
part("text").addEventListener("keydown", event => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  send();
});

// -- workspaces: their address begins with "#/", which a sign-in code never contains --------------------------

function asked() {
  const name = location.hash.slice(2);
  return PLACES.includes(name) ? name : "home";
}

function show_place(name) {
  place = name;
  document.body.dataset.place = name;
  for (const other of PLACES) part("place-" + other).hidden = other !== name;
  for (const way of document.querySelectorAll(".go")) {
    if (way.dataset.place === name) way.setAttribute("aria-current", "page");
    else way.removeAttribute("aria-current");
  }
  unfold(false);
  open_missions(false);
  draw();
}

function go(name) {
  const address = name === "home" ? location.pathname : "#/" + name;
  if (name !== place) history.pushState(null, "", address);
  show_place(name);
}

function show_tab(name) {
  for (const other of TABS) {
    part(other).hidden = other !== name;
    part("tab-" + other).setAttribute("aria-selected", other === name);
  }
  draw();
}

function unfold(yes) { // outside Home the conversation opens above the message field; in Create it takes its place
  const was = document.body.classList.contains("open");
  if (yes && !was) left_at = place === "create" ? document.activeElement : null;
  document.body.classList.toggle("open", yes);
  part("unfold").setAttribute("aria-expanded", yes);
  if (yes || place === "home") {
    document.body.classList.remove("news");
    part("unfold").querySelector("span").textContent = "Conversation";
    part("talk").scrollTop = part("talk").scrollHeight;
  }
  if (yes || !left_at) return;
  if (place === "create") {
    document.activeElement.blur();
    left_at.focus({preventScroll: true});
  }
  left_at = null;
}

function announce() {
  if (place === "home" || document.body.classList.contains("open")) return;
  document.body.classList.add("news");
  part("unfold").querySelector("span").textContent = "New answer";
}

function open_missions(yes) { // only where the window is too narrow to show them all the time
  document.body.classList.toggle("missions-open", yes);
  part("show-missions").setAttribute("aria-expanded", yes);
}

// -- drawing: once, and then only faded by the style; only the wave moves, and only while EREN works -----------

const LIGHT = {
  ready: {main: "123,92,255", warm: "178,98,255", hot: "238,228,255", power: 1, wave: 0.5},
  working: {main: "92,110,255", warm: "0,205,255", hot: "225,250,255", power: 1.15, wave: 1},
  stopped: {main: "72,80,112", warm: "84,88,120", hot: "130,138,165", power: 0.5, wave: 0.04},
};
LIGHT.unknown = LIGHT.stopped;
const ROUND = Math.PI * 2;
const rgba = (rgb, strength) => `rgba(${rgb},${strength})`;

function chance(seed) { // always the same picture
  return () => {
    seed = seed * 16807 % 2147483647;
    return (seed - 1) / 2147483646;
  };
}

function sheet(name) {
  const canvas = part(name);
  const scale = Math.min(devicePixelRatio || 1, 2);
  const [width, height] = [canvas.clientWidth, canvas.clientHeight];
  if (canvas.width !== Math.round(width * scale) || canvas.height !== Math.round(height * scale)) {
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
  }
  const pen = canvas.getContext("2d");
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.clearRect(0, 0, width, height);
  return [pen, width, height];
}

function size() {
  const stage = part("stage");
  return Math.max(46, Math.min(stage.clientHeight * 0.37, stage.clientWidth * 0.27, 250));
}

function draw_core() {
  const light = LIGHT[document.body.dataset.core];
  const R = size();
  const random = chance(7);
  part("name").style.setProperty("--r", R);
  {
    const [pen, width, height] = sheet("glow");
    const [x, y] = [width / 2, height / 2];
    const halo = pen.createRadialGradient(x, y, R * 0.75, x, y, R * 1.75);
    halo.addColorStop(0, rgba(light.main, 0));
    halo.addColorStop(0.24, rgba(light.main, 0.3 * light.power));
    halo.addColorStop(1, rgba(light.main, 0));
    pen.fillStyle = halo;
    pen.fillRect(0, 0, width, height);
  }
  const [pen, width, height] = sheet("ring");
  const [x, y] = [width / 2, height / 2];
  pen.globalCompositeOperation = "lighter";
  for (const [far, strength, thick] of [[1.1, 0.5, 1], [1.17, 0.28, 0.8], [1.29, 0.2, 0.8], [1.44, 0.11, 0.7]]) {
    for (let i = 0; i < 5; i++) { // thin outer rings with gaps
      const from = random() * ROUND;
      pen.strokeStyle = rgba(light.main, strength * light.power);
      pen.lineWidth = thick;
      pen.beginPath();
      pen.arc(x, y, R * far, from, from + 0.4 + random() * 1.5);
      pen.stroke();
    }
  }
  for (let i = 0; i < 90; i++) { // points of light
    const angle = random() * ROUND;
    const far = R * (1.04 + random() * random() * 0.62);
    pen.fillStyle = rgba(light.warm, (0.15 + random() * 0.55) * light.power);
    pen.beginPath();
    pen.arc(x + Math.cos(angle) * far, y + Math.sin(angle) * far, 0.5 + random() * 0.9, 0, ROUND);
    pen.fill();
  }
  for (let i = 0; i < 130; i++) { // the fine threads of the ring
    const [p, q] = [random() * ROUND, random() * ROUND];
    const waves = 2 + Math.floor(random() * 5);
    const swing = R * (0.01 + random() * random() * 0.1) * (random() > 0.42 ? 1 : -1);
    pen.strokeStyle = rgba(random() > 0.45 ? light.main : light.warm, (0.05 + random() * 0.13) * light.power);
    pen.lineWidth = 0.6 + random() * 0.8;
    pen.beginPath();
    for (let step = 0; step <= 150; step++) {
      const angle = step / 150 * ROUND;
      const far = R + swing * (0.5 + 0.5 * Math.sin(angle * waves + p)) * (0.6 + 0.4 * Math.sin(angle * 11 + q));
      pen.lineTo(x + Math.cos(angle) * far, y + Math.sin(angle) * far);
    }
    pen.stroke();
  }
  pen.globalCompositeOperation = "source-over"; // dark inside, so that the name can be read
  const inside = pen.createRadialGradient(x, y, R * 0.3, x, y, R * 0.9);
  inside.addColorStop(0, "rgba(0,1,9,.96)");
  inside.addColorStop(0.8, "rgba(2,2,14,.95)");
  inside.addColorStop(0.95, "rgba(10,7,36,.9)");
  inside.addColorStop(1, "rgba(34,22,92,.9)");
  pen.fillStyle = inside;
  pen.beginPath();
  pen.arc(x, y, R * 0.885, 0, ROUND);
  pen.fill();
  pen.save();
  pen.strokeStyle = rgba(light.warm, 0.8 * light.power);
  pen.shadowColor = rgba(light.main, 1);
  pen.shadowBlur = R * 0.07;
  pen.lineWidth = 1.2;
  pen.stroke();
  pen.restore();
  pen.globalCompositeOperation = "lighter";
  for (let i = 0; i < 34; i++) { // fine lightning at the upper edge
    let angle = -2.9 + random() * 2.6;
    let far = R * 0.885;
    pen.strokeStyle = rgba(random() > 0.5 ? light.warm : light.main, (0.2 + random() * 0.45) * light.power);
    pen.lineWidth = 0.8;
    pen.beginPath();
    for (let step = 0; step < 8; step++) {
      pen.lineTo(x + Math.cos(angle) * far, y + Math.sin(angle) * far);
      angle += (random() - 0.5) * 0.16;
      far = Math.min(R * 0.885, far - R * 0.016 * random());
    }
    pen.stroke();
  }
}

function draw_wave(time) { // the bright ring, its light points and the wave at both sides
  const look = document.body.dataset.core;
  const light = LIGHT[look];
  const R = size();
  const random = chance(11);
  const [pen, width, height] = sheet("wave");
  const [x, y] = [width / 2, height / 2];
  const reach = Math.min(width / 2 - R - 8, R * 1.9);
  for (const side of [-1, 1]) {
    for (let far = 0; far < reach; far += 3) {
      const near = Math.sin(Math.PI * Math.pow(far / reach, 0.7));
      const now = time / 420;
      const swing = Math.abs(Math.sin(far * 0.11 + now * 2.1) * 0.5 + Math.sin(far * 0.037 - now) * 0.8
        + Math.sin(far * 0.53 + side) * 0.35);
      const tall = Math.max(0.6, near * swing * R * 0.34 * light.wave);
      const at = x + side * (R + 4 + far);
      pen.strokeStyle = rgba(random() > 0.4 ? light.main : light.warm, 0.75 * (1 - far / reach) * light.power + 0.04);
      pen.lineWidth = 1.2;
      pen.beginPath();
      pen.moveTo(at, y - tall);
      pen.lineTo(at, y + tall);
      pen.stroke();
    }
  }
  const turn = time / 900;
  const sweep = pen.createConicGradient(-2.4 + turn, x, y);
  for (const [at, colour] of [[0, light.hot], [0.09, light.warm], [0.24, light.main], [0.4, light.warm],
    [0.55, light.main], [0.74, light.main], [0.91, light.warm], [1, light.hot]]) {
    sweep.addColorStop(at, rgba(colour, Math.min(1, light.power)));
  }
  pen.save();
  pen.strokeStyle = sweep;
  pen.shadowColor = rgba(light.main, 1);
  pen.shadowBlur = R * 0.18;
  pen.lineWidth = Math.max(1.8, R * 0.021);
  pen.beginPath();
  pen.arc(x, y, R, 0, ROUND);
  pen.stroke();
  pen.restore();
  if (light === LIGHT.stopped) return;
  pen.globalCompositeOperation = "lighter";
  for (const [angle, wide, strength] of [[0, 0.23, 1], [Math.PI, 0.23, 1], [-2.4 + turn, 0.2, 0.9]]) {
    const [cx, cy] = [x + Math.cos(angle) * R, y + Math.sin(angle) * R];
    const point = pen.createRadialGradient(cx, cy, 0, cx, cy, R * wide);
    point.addColorStop(0, rgba(light.hot, strength));
    point.addColorStop(0.18, rgba(light.warm, 0.55 * strength));
    point.addColorStop(1, rgba(light.warm, 0));
    pen.fillStyle = point;
    pen.fillRect(cx - R * wide, cy - R * wide, 2 * R * wide, 2 * R * wide);
  }
}

function draw_sky() { // a picture of what will come, without any data
  const [pen, width, height] = sheet("sky");
  const random = chance(23);
  for (let i = 0; i < 130; i++) {
    pen.fillStyle = rgba("149,161,183", 0.08 + random() * 0.3);
    pen.fillRect(random() * width, random() * height, 1.2, 1.2);
  }
  pen.globalCompositeOperation = "lighter";
  const groups = [[0.24, 0.36, 13], [0.52, 0.56, 20], [0.79, 0.34, 15], [0.8, 0.78, 9]];
  const hearts = groups.map(([gx, gy, count], group) => {
    const [x, y] = [gx * width, gy * height];
    const wide = Math.min(width, height) * 0.27;
    const colour = group % 2 ? "123,92,255" : "0,205,255";
    const mist = pen.createRadialGradient(x, y, 0, x, y, wide);
    mist.addColorStop(0, rgba(colour, 0.17));
    mist.addColorStop(1, rgba(colour, 0));
    pen.fillStyle = mist;
    pen.fillRect(x - wide, y - wide, wide * 2, wide * 2);
    const stars = [[x, y]];
    pen.strokeStyle = rgba(colour, 0.42);
    pen.lineWidth = 0.9;
    for (let i = 0; i < count; i++) { // each one is linked to the nearest that is already there
      const angle = random() * ROUND;
      const far = Math.sqrt(random()) * wide;
      const star = [x + Math.cos(angle) * far * 1.25, y + Math.sin(angle) * far * 0.8];
      const away = other => Math.hypot(other[0] - star[0], other[1] - star[1]);
      const next = stars.reduce((best, other) => away(other) < away(best) ? other : best);
      stars.push(star);
      pen.beginPath();
      pen.moveTo(...next);
      pen.lineTo(...star);
      pen.stroke();
    }
    pen.shadowColor = rgba(colour, 1);
    pen.shadowBlur = 9;
    stars.forEach((star, i) => {
      pen.fillStyle = i ? rgba(colour, 0.95) : "#FFF";
      pen.beginPath();
      pen.arc(...star, i ? 1.3 + random() * 1.9 : 5, 0, ROUND);
      pen.fill();
    });
    pen.shadowBlur = 0;
    return [x, y];
  });
  pen.strokeStyle = "rgba(202,213,226,.17)";
  for (const [from, to] of [[0, 1], [1, 2], [1, 3]]) {
    pen.beginPath();
    pen.moveTo(...hearts[from]);
    pen.lineTo(...hearts[to]);
    pen.stroke();
  }
}

function draw() {
  cancelAnimationFrame(frame);
  if (place === "learn" && !part("galaxy").hidden) draw_sky();
  if (place !== "home") return;
  draw_core();
  draw_wave(0);
  if (document.body.dataset.core !== "working" || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  let last = 0;
  const step = now => {
    if (now - last > 40) {
      draw_wave(now);
      last = now;
    }
    frame = requestAnimationFrame(step);
  };
  frame = requestAnimationFrame(step);
}

// -- start ----------------------------------------------------------------------------------------------------

for (const way of document.querySelectorAll(".go")) way.addEventListener("click", () => go(way.dataset.place));
for (const name of TABS) part("tab-" + name).addEventListener("click", () => show_tab(name));
part("to-galaxy").addEventListener("click", () => {
  show_tab("galaxy");
  go("learn");
});
part("unfold").addEventListener("click", () => unfold(!document.body.classList.contains("open")));
part("back").addEventListener("click", () => unfold(false));
for (const way of document.querySelectorAll("[data-go]")) way.addEventListener("click", () => {
  if (way.dataset.go !== "conversation") go(way.dataset.go);
  else {
    unfold(true);
    part("text").focus();
  }
});
part("show-missions").addEventListener("click", () => {
  open_missions(true);
  part("close-missions").focus();
});
part("close-missions").addEventListener("click", () => {
  open_missions(false);
  part("show-missions").focus();
});
addEventListener("keydown", event => {
  if (event.ctrlKey && event.key.toLowerCase() === "k") {
    event.preventDefault();
    const yes = place === "home" || !document.body.classList.contains("open");
    unfold(yes);
    if (yes || place !== "create") part("text").focus(); // Create gets the keyboard back where it was
  } else if (event.key === "Escape") {
    unfold(false);
    open_missions(false);
  } else if (!event.ctrlKey && !event.altKey && !event.metaKey && event.target !== part("text")) {
    if (PLACES[event.key - 1]) go(PLACES[event.key - 1]);
  }
});
function arrive() { // at the start, with a new link in the same tab, or with "back"
  const code = location.hash.length > 1 && !location.hash.startsWith("#/");
  show_place(code ? "home" : asked());
  return code;
}
addEventListener("hashchange", () => {
  if (arrive()) begin(); // the browser does not load the page again
});
addEventListener("popstate", () => {
  if (!location.hash || location.hash.startsWith("#/")) show_place(asked());
});
new ResizeObserver(draw).observe(part("stage"));
arrive();
begin();
}
