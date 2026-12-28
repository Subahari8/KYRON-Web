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
const MODE = {normal: "Normal", gaming: "Gaming", creation: "Editing"};
const SESSION_ENDED = "Session ended. Press Enter in KYRON's window for a new link.";
const STOPPED = "KYRON was stopped. Start it again and use the new link.";
const LOST = "No connection to KYRON. Trying again ...";
const TOO_MANY = "Too many KYRON tabs are open. Please close some.";

const LOOK = {Ready: "ready", Working: "working", Stopped: "stopped"}; // of EREN's core; anything else is "unknown"
const PLACES = ["home", "create", "develop", "record", "learn", "projects", "system"]; // also the keys 1 to 7
const TABS = ["galaxy", "notes", "cards", "flashcards"]; // in Learn; the last one is EREN's experience

const part = name => document.getElementById(name);
const pause = seconds => new Promise(done => setTimeout(done, seconds * 1000));

let key = null;
let session = 0; // grows with every sign-in, so that whatever belongs to an earlier one ends
let shown = 0; // the number of the last event on the page
let run = null; // the key of the run whose conversation is on the page
let sending = false;
let place = "home";
let docked = false; // whether the conversation stands beside the workspaces
let code_news = 0; // changes with everything about the user's code
let code_seen = false; // whether the projects are on the page already
let left_at = document.body; // where the keyboard was before the conversation took the place of the workspace
let frame = 0;
let mode = ""; // KYRON's, not of the page
let told = 0; // the number of the newest notification that this page has shown or counted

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

function mode_is(name) {
  mode = name;
  part("mode").querySelector("b").textContent = MODE[name] || "Unknown";
}

function core(name) {
  const look = LOOK[name] || "unknown";
  part("core").querySelector("b").textContent = part("system-core").textContent = name;
  part("state").textContent = look === "unknown" ? "Not connected" : name;
  part("eren-state").textContent = {ready: "Online", working: "Working"}[look] || "Offline";
  if (look === "unknown" || look === "stopped") mode_is("");
  if (document.body.dataset.core === look) return;
  document.body.dataset.core = look;
  draw();
}

function allow(yes) {
  part("text").disabled = !yes;
  part("send").disabled = !yes || sending;
  enable_options();
  aloud_is();
}

function end(text, name = "Unknown") {
  session += 1;
  hush();
  key = null;
  sessionStorage.removeItem(KEY);
  core(name);
  busy(false);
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
    waiting.clear();
    texts.clear();
    last_line = 0;
    part("pops").replaceChildren();
    shown = 0;
    told = 0;
    popped = 0;
    run = key;
    code_seen = false;
    tabs_told = "";
    place_told = "";
    touched_seen = null;
  }
  say("");
  ask_quick("show");
  open_code();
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
      if (first) measure();
      if (first) count_stars();
      if (first) greet();
      if (first && document.body.classList.contains("open")) part("text").focus();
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

const waiting = new Set(); // messages that have no answer yet
const texts = new Map(); // their texts, for an answer that does not stand directly below its message
let last_line = 0; // the request of the last message, or 0 after an answer

function busy(working, step) { // the first one is the one EREN works on
  part("busy").querySelector("span").textContent = step ? "EREN is working: " + step[0].toLowerCase() + step.slice(1) + "." : "EREN is working on an answer.";
  part("busy").hidden = !working || !waiting.size;
  part("halt").disabled = false;
}

part("halt").addEventListener("click", async () => {
  hush();
  const mine = session;
  const [request] = waiting;
  if (request === undefined) return;
  part("halt").disabled = true;
  try {
    const reply = await ask("cancel", {request});
    if (mine === session && reply.status === 401) end(SESSION_ENDED);
    else if (mine === session && !(reply.status === 200 && reply.data.stopped)) part("halt").disabled = false;
  } catch {
    part("halt").disabled = false; // the updates tell about a lost connection
  }
});

function show(updates, known) { // known: the conversation so far, which is no news
  core(CORE[updates.state] || "Unknown");
  mode_is(updates.mode);
  no_speech = updates.speaking;
  speaks = updates.speaks;
  speaks_alerts = updates.speaks_alerts;
  aloud_is();
  if (known) called = updates.alert; // what came before this page is not said
  else while (called < updates.alert) alert_aloud(called += 1);
  const model = updates.model;
  part("model").querySelector("b").textContent = part("system-model").textContent =
    (MODEL[model.state] || MODEL.unavailable) + (model.problem ? " (" + model.problem + ")" : "");
  if (updates.missed) say("Older messages are no longer shown.");
  const page = part("talk");
  const atEnd = at_the_end || page.scrollHeight - page.scrollTop - page.clientHeight < 80;
  for (const event of updates.events) {
    if (event.number <= shown) continue;
    shown = event.number;
    const question = event.kind === "answer" && last_line !== event.request ? texts.get(event.request) : undefined;
    const texts_before = texts.get(event.request) || "";
    if (event.kind === "message") {
      waiting.add(event.request);
      texts.set(event.request, event.text);
    } else if (event.kind !== "card") { // a card comes before the answer, which is still awaited
      waiting.delete(event.request);
      texts.delete(event.request);
    }
    last_line = event.kind === "message" ? event.request : 0;
    const line = document.createElement("li");
    const who = document.createElement("b");
    const words = document.createElement("span");
    line.className = event.kind === "message" ? "message" : "answer";
    who.textContent = event.kind === "message" ? "You" : "EREN";
    if (event.kind === "message") words.textContent = event.text;
    else words.append(...with_code(event, texts_before, known));
    line.append(who);
    if (question !== undefined) {
      const to = document.createElement("q");
      to.textContent = question;
      line.append(to);
    }
    line.append(words);
    page.append(line);
    if (event.kind === "card") {
      line.classList.add("card");
      who.textContent = "EREN's experience";
      if (!known) announce();
    } else if (line.className === "answer" && !known) {
      announce();
      answered.add(event.request);
      say_aloud(event.request);
    }
  }
  if (clicked && !waiting.size) clicked = 0; // answered, and the options are the same
  show_options(updates.options, known);
  busy(updates.state === "processing", updates.step);
  news_of(updates.news, known);
  steps_are(updates.step);
  if (known || updates.missions !== missions_seen) ask_missions();
  missions_seen = updates.missions;
  if (known || updates.health !== health_seen) ask_health("show");
  health_seen = updates.health;
  if (known || updates.experience !== experience_seen) ask_experience("show");
  experience_seen = updates.experience;
  if (!known && updates.show !== show_seen && !document.hidden) show_in_galaxy(updates.place);
  show_seen = updates.show;
  if (!known && updates.go !== go_seen && !document.hidden) go_along(updates.to);
  go_seen = updates.go;
  if (known || updates.projects !== cards_news) ask_projects("show");
  cards_news = updates.projects;
  if (known || updates.notes !== jots_news) renew_jots();
  jots_news = updates.notes;
  if (place === "system" && updates.computer !== computer_news) {
    ask_computer("show");
    ask_details("show");
  }
  computer_news = updates.computer;
  if (known || updates.recording !== record_news) ask_record("show");
  record_news = updates.recording;
  if (known || updates.cards !== flash_news) ask_flash("show");
  flash_news = updates.cards;
  if (code_seen && updates.code !== code_news) ask_results(!known);
  else if (!known && updates.code !== code_news && !document.hidden) ask_results(true); // EREN was asked before Develop was opened
  code_news = updates.code;
  if (atEnd) page.scrollTop = page.scrollHeight;
}

const CODE = /```([A-Za-z0-9+#.-]*)[^\n]*\n([\s\S]*?)(?:```|$)/g;
const CODE_NAMES = {py: "Python", python: "Python", js: "JavaScript", javascript: "JavaScript", html: "HTML", css: "CSS", json: "JSON"};

function with_code(event, question, known) { // an answer as text, and what is code in it as one line with a button
  const parts = [], text = event.text;
  let at = 0, longest = null;
  for (const found of text.matchAll(CODE)) {
    const code = found[2].replace(/\n$/, ""), lines = code.split("\n").length;
    if (lines < 3) continue; // a single command stays a part of the sentence
    parts.push(text.slice(at, found.index).trim());
    at = found.index + found[0].length;
    const box = document.createElement("div"), more = document.createElement("details"), title = document.createElement("summary"), page = document.createElement("pre"), button = document.createElement("button");
    box.className = "code";
    title.textContent = lines + " lines of " + (CODE_NAMES[found[1].toLowerCase()] || "code");
    page.textContent = code;
    more.append(title, page);
    button.type = "button";
    button.textContent = "Put it into Develop";
    const put = () => code_to_develop(box, button, question, found[1].toLowerCase(), code);
    button.addEventListener("click", put);
    box.append(more, button);
    parts.push(box);
    if (!longest || lines > longest.lines) longest = {lines, put};
  }
  parts.push(at ? text.slice(at).trim() : text);
  if (longest && !known && place === "develop" && own.has(event.request)) longest.put(); // asked for in Develop, so it belongs there
  return parts;
}

async function code_to_develop(box, button, question, kind, code) { // always a new file; nothing is written over and nothing is run
  button.disabled = true;
  const data = await ask_code("wrote " + question.replace(/\s+/g, " ").slice(0, 200) + "\n" + kind + "\n" + code);
  const told = document.createElement("p");
  told.textContent = data.problem || "It is in Develop as " + data.name + ". Press Run there to try it.";
  box.append(told);
  button.disabled = !data.problem;
  if (data.problem) return;
  button.remove();
  code_seen = true;
  if (!part("code-frame").getAttribute("src")) part("code-frame").src = "/editor/";
  show_projects(data);
  show_tree();
  if (place !== "develop") go("develop");
  open_file(data.key);
}

async function send(words) { // "words" from a button; otherwise what is written in the field, which only then is emptied
  const field = part("text");
  const text = words || field.value;
  if (sending || field.disabled || !text.trim()) return;
  if ([...text.trim()].length > LIMIT) {
    say("A message can have at most 2,000 characters.");
    return;
  }
  const mine = session;
  const at_home = place === "home" && !document.body.classList.contains("open");
  sending = true;
  texts_sent += 1;
  part("send").disabled = true;
  say("");
  hush();
  if (speaks) open_speech(); // only something the user does may allow sound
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
    if (!words && field.value === text) field.value = "";
    own.add(reply.data.request);
    say_aloud(reply.data.request); // if the answer was faster
    if (at_home && place === "home") talk(true); // for the answer; not if another workspace was chosen meanwhile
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

// -- EREN's voice: KYRON makes the sound of one sentence after another; only answers to messages of this page are spoken --

const PITCH = 24000; // samples a second of EREN's voice
const own = new Set(); // the messages of this page
const answered = new Set(); // what has been answered since this page is open
let speaks = false; // as KYRON says it
let speaks_alerts = false;
let called = 0; // the number of the newest alert
let no_speech = "Voice is not available."; // why, as KYRON says it, or empty
let speech = null; // the browser's sound
let source = null; // the sentence that is heard now
let turn = 0; // grows with every silence, so that whatever belongs to an earlier one ends
let line_up = []; // the answers and alerts that wait to be spoken
let speaking = false;

function aloud_is() {
  const button = part("aloud");
  button.disabled = no_speech !== "" || part("text").disabled;
  button.title = no_speech;
  button.setAttribute("aria-label", no_speech || (speaks ? "EREN's voice is on" : "EREN's voice is off"));
  button.setAttribute("aria-pressed", speaks);
  button.querySelector("span").textContent = speaks ? "Voice on" : "Voice off";
  part("spoken-alerts").disabled = button.disabled;
  part("spoken-alerts").title = no_speech;
  part("spoken-alerts").setAttribute("aria-checked", speaks_alerts);
  part("spoken-alerts").textContent = "Spoken alerts: " + (speaks_alerts ? "ON" : "OFF");
  if ((!speaks && !speaks_alerts) || no_speech || mode === "gaming") hush();
}

function hush() { // silence now; returns whether something was to be heard
  const was = speaking;
  turn += 1;
  line_up = [];
  speaking = false;
  if (source !== null) source.stop();
  source = null;
  return was;
}

function open_speech() {
  if (speech === null) speech = new AudioContext({sampleRate: PITCH});
  speech.resume();
}

function say_aloud(request) {
  if (!own.has(request) || !answered.has(request)) return;
  own.delete(request); // each one once
  if (!speaks || mode === "gaming") return;
  line_up.push(request);
  if (!speaking) speak(turn);
}

function alert_aloud(number) { // KYRON gives it to the first page that asks
  if (!speaks_alerts || mode === "gaming" || !navigator.userActivation.hasBeenActive) return; // Brave allows no sound before
  line_up.push("a" + number);
  go_on();
}

function go_on() { // never into an answer
  if (!speaking && line_up.length) speak(turn);
}

async function speak(mine) {
  speaking = true;
  try {
    while (mine === turn && line_up.length) {
      const request = line_up.shift();
      let next = sound_of(request, 0);
      for (let piece = 1; mine === turn; piece += 1) {
        const sound = await next;
        if (mine !== turn || !sound.length) break;
        next = sound_of(request, piece); // while this one is heard
        await play(sound);
      }
    }
  } catch {
    // the text is on the page
  }
  if (mine === turn) speaking = false;
}

async function sound_of(request, piece) {
  try {
    const reply = await fetch("/api/speak", {
      method: "POST", headers: {"Content-Type": "application/json", "X-KYRON-Key": key}, body: JSON.stringify({piece: request + "/" + piece}),
      cache: "no-store", credentials: "omit", redirect: "error",
    });
    return new Int16Array(reply.status === 200 ? await reply.arrayBuffer() : 0);
  } catch {
    return new Int16Array(0);
  }
}

function play(sound) {
  open_speech();
  const buffer = speech.createBuffer(1, sound.length, PITCH);
  const samples = buffer.getChannelData(0);
  for (let at = 0; at < sound.length; at += 1) samples[at] = sound[at] / 32768;
  const one = source = speech.createBufferSource();
  one.buffer = buffer;
  one.connect(speech.destination);
  return new Promise(done => {
    one.addEventListener("ended", done);
    one.start();
  });
}

part("aloud").addEventListener("click", async () => {
  const mine = session;
  const on = !speaks;
  if (on) open_speech();
  else hush();
  try {
    const reply = await ask("speaks", {mode: on ? "on" : "off"});
    if (mine !== session) return;
    if (reply.status === 401) end(SESSION_ENDED);
    else if (reply.status !== 200) say(reply.data.error);
    else {
      speaks = reply.data.speaks;
      aloud_is();
      say(reply.data.problem);
    }
  } catch {
    // the updates tell about a lost connection
  }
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
    if (way.dataset.place === name) {
      part("back").textContent = name === "home" ? "Back to Home" : "Close";
      part("h-talk").textContent = name === "home" ? "Conversation with EREN" : "EREN in " + way.textContent.trim();
    }
  }
  const about = part("missions-" + name) ? name : "now"; // what Mission Center tells about
  for (const set of document.querySelectorAll("#missions > div")) set.hidden = set.id !== "missions-" + about;
  const title = name === "learn" ? "Learning" : "Mission Center";
  part("missions").querySelector(".soon").hidden = ["now", "projects", "system", "record"].includes(about); // the others are not connected yet
  part("missions").querySelector("h2").textContent = part("show-missions").textContent = title;
  part("missions").setAttribute("aria-label", title);
  left_at = document.activeElement; // the keyboard stays at what led here
  document.body.classList.toggle("open", docked && name !== "home"); // the dock goes along; Home has its own large field
  part("eren-panel").setAttribute("aria-expanded", docked && name !== "home");
  tell_place();
  tell_where();
  if (name === "projects" && key !== null) ask_projects("show"); // also if an answer was lost
  if (name === "system" && key !== null) {
    ask_computer("show");
    ask_details("show");
  }
  if (name === "record" && key !== null) ask_record("show");
  if (name === "learn" && key !== null) {
    ask_flash("show");
    ask_jots("show");
  }
  else if (key !== null) save_jot(); // not while the page is still being made
  open_missions(false);
  draw();
  measure();
  count_stars();
  open_code();
}

function go(name) {
  const address = name === "home" ? location.pathname : "#/" + name;
  if (name !== place) history.pushState(null, "", address);
  show_place(name);
}

function show_tab(name, all) {
  for (const other of all) {
    part(other).hidden = other !== name;
    part("tab-" + other).setAttribute("aria-selected", other === name);
  }
  if (all === TABS) document.body.dataset.tab = name; // the galaxy uses the whole window
  if (all === TABS) tell_where();
  if (all === TABS && name !== "notes" && key !== null) save_jot();
  draw();
  if (all === TABS) count_stars();
}

function talk(yes) { // the one conversation takes the place of the workspace, whichever it is, and gives it back
  const was = document.body.classList.contains("open");
  if (yes === was) return;
  if (yes) left_at = document.activeElement;
  document.body.classList.toggle("open", yes);
  docked = yes;
  part("eren-panel").setAttribute("aria-expanded", yes);
  if (yes) {
    part("news").hidden = true;
    part("talk").scrollTop = part("talk").scrollHeight;
    part("text").focus();
  } else {
    draw(); // Home has less height again, because its input is back
    measure();
    document.activeElement.blur();
    left_at.focus({preventScroll: true});
  }
}

let quick = {}; // for every workspace the messages on its buttons; an empty text is a place without a button

function ways() { // what every shortcut sends now, by its number
  const all = new Map();
  (quick[place] || []).forEach((words, at) => { if (words) all.set(at + 1, words); });
  return all;
}

// -- the options: what can be clicked now. KYRON makes them; a click only names the place in the list --------------

const AT_ONCE = 8;
let offered = {number: 0, asks: false, field: "", options: [], back: false, cancel: false};
let all_options = false; // "More" was pressed for these
let clicked = 0; // the number of the options of which one was clicked just now

function show_options(now, known) {
  if (!now.options) return;
  const news = now.number !== offered.number, inside = part("options").contains(document.activeElement);
  offered = now;
  if (news) all_options = false;
  if (clicked && clicked !== now.number) clicked = 0;
  if (!news && part("choices").children.length) return enable_options();
  part("options-head").textContent = now.asks ? (now.field && !now.options.length ? "Please write it:" : now.field ? "Choose, or write it:" : "Choose the best answer:") : "What do you want to do?";
  part("options").classList.toggle("asks", now.asks);
  part("text").placeholder = now.asks && now.field ? now.field : "Write a command or a name…";
  draw_options();
  if (now.asks && now.field && !known && document.body.classList.contains("open")) part("text").focus();
  else if (inside && !known) part("choices").querySelector("button")?.focus();
}

function draw_options() {
  const shown = all_options ? offered.options : offered.options.slice(0, offered.options.length === AT_ONCE + 1 ? AT_ONCE + 1 : AT_ONCE);
  part("choices").replaceChildren(...shown.map((one, at) => {
    const button = document.createElement("button"), label = document.createElement("b");
    button.type = "button";
    label.textContent = one.label;
    button.title = one.hint ? one.label + ": " + one.hint : one.label;
    button.append(label);
    if (one.hint) {
      const hint = document.createElement("small");
      hint.textContent = one.hint;
      button.append(hint);
    }
    button.addEventListener("click", () => choose(at));
    return button;
  }));
  part("options-other").hidden = offered.field !== "";
  part("options-back").hidden = !offered.back;
  part("options-cancel").hidden = !offered.cancel;
  part("options-more").hidden = shown.length === offered.options.length && !all_options;
  part("options-more").textContent = all_options ? "Fewer" : "More";
  part("options-more").setAttribute("aria-expanded", all_options);
  part("change-ways").hidden = offered.asks;
  enable_options();
}

function enable_options() {
  const no = part("text").disabled || clicked !== 0;
  for (const button of part("options").querySelectorAll("button")) button.disabled = no;
}

async function choose(at) { // -1 is "Back", -2 is "Cancel"
  if (sending || clicked || part("text").disabled) return;
  const mine = session, number = offered.number;
  sending = true;
  clicked = number;
  texts_sent += 1;
  enable_options();
  part("send").disabled = true;
  say("");
  hush();
  if (speaks) open_speech();
  let reply = null;
  try {
    reply = await ask("home", {do: "choose " + number + " " + at});
  } catch {
    // told below; clicking again by itself could do the same twice
  }
  sending = false;
  if (mine !== session) return;
  part("send").disabled = part("text").disabled;
  if (reply?.status === 401) return end(SESSION_ENDED);
  if (reply?.status === 200 && reply.data.request) {
    own.add(reply.data.request);
    say_aloud(reply.data.request); // if the answer was faster
    return;
  }
  clicked = 0;
  enable_options();
  if (reply === null) say("It is unknown whether EREN received this. It was not sent again.");
  else say(reply.status === 200 ? "The options have changed meanwhile. Please choose again." : reply.data.error);
}

part("options-back").addEventListener("click", () => choose(-1));
part("options-cancel").addEventListener("click", () => choose(-2));
part("options-more").addEventListener("click", () => {
  all_options = !all_options;
  draw_options();
});
part("options-other").addEventListener("click", () => {
  if (!offered.field) part("text").placeholder = "Write what you want…";
  part("text").focus();
});
part("change-ways").addEventListener("click", open_quick);

function send_way(number) { // a shortcut; the answer shall be seen
  const words = ways().get(number);
  if (!words || sending || part("text").disabled) return;
  if (!document.body.classList.contains("open")) talk(true);
  send(words);
}

async function ask_quick(what) { // returns what to tell, or null if it did not work
  const mine = session;
  let reply = null;
  try {
    reply = await ask("quick", {do: what});
  } catch {
    // told by whoever asked
  }
  if (mine !== session || reply === null) return "KYRON did not answer.";
  if (reply.status === 401) end(SESSION_ENDED);
  if (reply.status !== 200) return reply.data.error;
  quick = reply.data.places;
  return reply.data.told;
}

function open_quick() {
  part("quick-problem").textContent = "";
  document.querySelectorAll("#quick-form input").forEach((field, at) => { field.value = (quick[place] || [])[at] || ""; });
  part("h-quick").textContent = "Your buttons in " + place[0].toUpperCase() + place.slice(1);
  part("own-ways").showModal();
}

part("close-quick").addEventListener("click", () => part("own-ways").close());
part("quick-form").addEventListener("submit", async event => {
  event.preventDefault();
  const told = await ask_quick(JSON.stringify({place, messages: [...document.querySelectorAll("#quick-form input")].map(field => field.value)}));
  if (told) part("quick-problem").textContent = told;
  else part("own-ways").close();
});

part("first-ways").addEventListener("click", async () => {
  const told = await ask_quick(JSON.stringify({place, messages: null}));
  if (told) part("quick-problem").textContent = told;
  else part("own-ways").close();
});

let at_the_end = true; // the talk is scrolled to its newest line, and stays there when the options need more room
part("talk").addEventListener("scroll", () => { at_the_end = part("talk").scrollHeight - part("talk").scrollTop - part("talk").clientHeight < 80; });
new ResizeObserver(() => { if (at_the_end) part("talk").scrollTop = part("talk").scrollHeight; }).observe(part("talk"));

function announce() {
  if (!document.body.classList.contains("open")) part("news").hidden = false;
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

let zoom = 1; // of the galaxy

function place_stars(width, height) { // the buttons over the sky; in a high window the galaxy stands upright
  const upright = width < height * 1.1;
  const middle = new Map();
  for (const star of document.querySelectorAll("#galaxy [data-x]")) {
    const [x, y] = [Number(star.dataset.x), Number(star.dataset.y)];
    const [far, high] = upright ? [y, x * 0.84] : [x, y];
    const [w, h] = [star.offsetWidth / 2 + 6, star.offsetHeight / 2 + 6];
    const inside = (value, half, whole) => zoom > 1 ? value : Math.max(half, Math.min(whole - half, value));
    const left = inside(((far - 0.5) * zoom + 0.5) * width, w, width);
    const top = inside(((high - 0.5) * zoom + 0.5) * height, h, height);
    star.style.setProperty("left", left + "px");
    star.style.setProperty("top", top + "px");
    middle.set(star, [left, top]);
  }
  return middle;
}

const COLOURS = {cyan: "0,205,255", violet: "168,85,247", gold: "255,196,60", blue: "92,110,255", green: "30,215,130"};

function draw_sky() { // the kinds of knowledge and how they belong together; there is no data in it yet
  const [pen, width, height] = sheet("sky");
  const middle = place_stars(width, height);
  const random = chance(23);
  const cloud = (x, y, far, colour, strength) => {
    const mist = pen.createRadialGradient(x, y, 0, x, y, far);
    mist.addColorStop(0, rgba(colour, strength));
    mist.addColorStop(1, rgba(colour, 0));
    pen.fillStyle = mist;
    pen.fillRect(x - far, y - far, far * 2, far * 2);
  };
  const short = Math.min(width, height);
  pen.globalCompositeOperation = "lighter";
  cloud(width * 0.08, height * 0.3, short * 0.5, COLOURS.violet, 0.13);
  cloud(width * 0.95, height * 0.18, short * 0.42, COLOURS.blue, 0.15);
  cloud(width * 0.2, height * 0.95, short * 0.5, COLOURS.cyan, 0.1);
  cloud(width * 0.9, height * 0.95, short * 0.55, COLOURS.violet, 0.15);
  for (let i = 0; i < 420; i++) {
    pen.fillStyle = rgba(i % 5 ? "190,200,235" : "160,120,255", 0.15 + random() * 0.6);
    const large = 0.7 + random() * 1.3;
    pen.fillRect(random() * width, random() * height, large, large);
  }
  for (const [side, colour] of [[0, COLOURS.cyan], [1, COLOURS.violet]]) { // hills of light in the lower corners
    for (let line = 0; line < 13; line++) {
      pen.strokeStyle = rgba(colour, 0.12 + line * 0.014);
      pen.lineWidth = 0.8;
      pen.beginPath();
      for (let step = 0; step <= 40; step++) {
        const along = step / 40;
        const x = side ? width - along * width * 0.42 : along * width * 0.42;
        const hill = Math.sin(along * 5 + line * 0.22 + side) * 0.03 + (1 - along) * 0.13;
        pen.lineTo(x, height * (1.01 - hill * (1 - line * 0.05)) + line * 3);
      }
      pen.stroke();
    }
  }
  keep_folder();
  const heart = middle.get(part("heart"));
  const references = part("references"); // the collections belong to it
  const link = (from, to, colour, strength, bend) => {
    const [mx, my] = [(from[0] + to[0]) / 2, (from[1] + to[1]) / 2];
    const over = [mx - (to[1] - from[1]) * bend, my + (to[0] - from[0]) * bend];
    pen.strokeStyle = rgba(colour, strength);
    pen.lineWidth = 1.5;
    pen.beginPath();
    pen.moveTo(...from);
    pen.quadraticCurveTo(...over, ...to);
    pen.stroke();
    for (const t of [0.42, 0.68]) { // light points on the way
      const at = axis => (1 - t) ** 2 * from[axis] + 2 * t * (1 - t) * over[axis] + t ** 2 * to[axis];
      cloud(at(0), at(1), 8, colour, 0.9);
    }
  };
  let bend = 0.14;
  for (const [star, at] of middle) {
    if (star.id === "heart") continue;
    const colour = COLOURS[Object.keys(COLOURS).find(name => star.classList.contains(name))];
    const own = star.classList.contains("own");
    const from = own ? middle.get(references) : heart;
    link(from, at, colour, own ? 0.4 : 0.6, bend = -bend);
    cloud(...at, star.offsetHeight * (own ? 1 : 1.05), colour, own ? 0.16 : 0.34);
  }
  const R = part("heart").offsetWidth / 2;
  cloud(...heart, R * 2.1, COLOURS.violet, 0.6);
  cloud(heart[0] - R * 0.7, heart[1] + R * 0.3, R * 1.4, COLOURS.cyan, 0.35);
  for (let ring = 0; ring < 5; ring++) { // like a planet
    pen.strokeStyle = rgba(ring % 2 ? COLOURS.violet : COLOURS.cyan, 0.55 - ring * 0.08);
    pen.lineWidth = 2.4 - ring * 0.35;
    pen.beginPath();
    pen.ellipse(...heart, R * (1.36 + ring * 0.07), R * (0.34 + ring * 0.025), -0.09, 0, ROUND);
    pen.stroke();
  }
}

// -- the floating panel with the contents of a star. The page can read no files: the folders are the planned order,
// and everything in them is empty until a source is connected -------------------------------------------------

const KINDS = ["Videos", "Pictures", "Documents", "Other files"]; // what a collection of references can hold
const INSIDE = {
  "Notes": ["Editing workflows", "Software commands", "Research", "Tutorials", "Project ideas", "Personal knowledge",
    "Technical documentation"],
  "Resources": ["Documents", "Links", "Other files"],
  "References": [...document.querySelectorAll(".star.own")].map(star => star.textContent.trim()),
};
const SYMBOLS = {"Videos": "run", "Pictures": "image", "Documents": "pdf", "Verified experience": "guard"};
for (const star of document.querySelectorAll(".star")) {
  SYMBOLS[star.textContent.trim()] = star.querySelector("use").getAttribute("href").slice(3);
}
const EDGE = 8; // between the panel and what it must not cover
let folder = []; // the names from the star down to the open folder; empty: the panel is closed
let folder_way = []; // for each of them, what KYRON is asked for: a fixed place, or the number of a folder
let folder_star = null; // the star that opened it
let panel = null; // where the panel lies: x, y, w, h
let looked = 0; // counts the questions about folders, so that a late answer changes nothing
let shown_key = 0; // the number of the open folder itself
let show_seen = 0; // what EREN has shown last
let asked_item = 0; // the file that waits for a yes
let touched_item = 0; // the file that was opened last in this folder
let counts = {}; // how many files a star holds
const LEADS = {"EREN experience": "flashcards", Notes: "notes", "Learning cards": "cards", Flashcards: "cards", Projects: "projects"}; // stars that lead to a page of their own
const LESSONS = "EREN experience"; // the star that leads to the cards of what EREN has learned
let lessons = []; // these cards, the newest first
const REAL = ["References", "Videos", "Images", "Resources", "Folders"]; // the stars with real folders behind them
const is_real = names => REAL.includes(names[0]);

function folders_in(names) {
  if (names.length === 1) return INSIDE[names[0]] || [];
  return names[0] === "References" && names.length === 2 ? KINDS : [];
}

function symbol(name) {
  const icon = part("folder-icon").firstElementChild.cloneNode(true);
  icon.querySelector("use").setAttribute("href", "#i-" + (SYMBOLS[name] || "projects"));
  return icon;
}

function show_folder(names, way) { // way: as folder_way; without it, the fixed places
  folder = names;
  folder_way = way || names.map((_, at) => names.slice(0, at + 1).join("/"));
  const name = names.at(-1);
  const real = is_real(names);
  part("folder-icon").replaceChildren(symbol(name));
  part("folder-name").textContent = name;
  part("folder-text").textContent = names.length > 1 ? "Part of " + names.at(-2) : folder_star.dataset.about;
  part("folder-path").textContent = names.join(" › ");
  part("folder-back").disabled = names.length === 1;
  part("folder").querySelector(".soon").hidden = real;
  ask_again(0, "");
  show_about(null, null);
  shown_key = touched_item = 0;
  tell_where();
  part("folder-show").hidden = part("folder-make").hidden = true;
  const inside = folders_in(names).map(one => ({name: one, place: [...names, one].join("/"), key: 0, folder: true, files: real ? null : 0}));
  show_lines(inside);
  part("folder-hint").textContent = real ? "Looking..." : inside.length ? "Select a folder to see what is in it." : "Nothing is connected yet.";
  part("folder-why").textContent = "Files will be shown with their picture, name and type.";
  if (real) look_into_folder();
}

const KIND_SYMBOL = {Videos: "run", Images: "image", Audio: "sound", Documents: "pdf"};
const amount = (number, one) => number + " " + one + (number === 1 ? "" : "s");
const seen_tiles = new IntersectionObserver(all => {
  for (const one of all) if (one.isIntersecting) {
    seen_tiles.unobserve(one.target);
    wanted.push(one.target);
    draw_tiles();
  }
}, {root: part("folder-items")});
let wanted = []; // tiles whose small picture is still missing
let drawing = 0;

async function draw_tiles() { // a few at once; only what can be seen is asked for
  while (drawing < 3 && wanted.length) {
    const tile = wanted.shift();
    if (!tile.isConnected || key === null) continue;
    drawing += 1;
    draw_tile(tile).catch(() => {}).finally(() => {
      drawing -= 1;
      draw_tiles();
    });
  }
}

async function draw_tile(tile) {
  const reply = await fetch("/api/picture", {method: "POST", headers: {"Content-Type": "application/json", "X-KYRON-Key": key},
    body: JSON.stringify({key: Number(tile.dataset.key)})});
  if (reply.status !== 200) return;
  const data = await reply.blob();
  if (!data.size || !tile.isConnected) return;
  const small = await createImageBitmap(data);
  const canvas = document.createElement("canvas");
  canvas.width = small.width;
  canvas.height = small.height;
  canvas.setAttribute("aria-hidden", "true");
  canvas.getContext("2d").drawImage(small, 0, 0);
  small.close();
  const icon = tile.querySelector(".icon");
  if (icon) icon.replaceWith(canvas);
}

function show_lines(lines) {
  seen_tiles.disconnect();
  wanted = [];
  part("folder-items").replaceChildren(...lines.map(one => {
    const line = document.createElement("li");
    const way = document.createElement("button");
    const words = document.createElement("span");
    const state = document.createElement("small");
    way.type = "button";
    words.textContent = one.name;
    way.title = one.name;
    if (one.folder) {
      state.textContent = one.files === null ? "" : one.files ? amount(one.files, "file") : "Empty";
      way.append(symbol(one.name), words, state);
      way.addEventListener("click", () => {
        show_folder([...folder, one.name], [...folder_way, one.place || String(one.key)]);
        part("folder-back").focus(); // the pressed button is gone; the keyboard stays in the panel
      });
    } else {
      state.textContent = [one.ending.toUpperCase(), size_of(one.size)].filter(Boolean).join(", ");
      const icon = symbol("");
      icon.querySelector("use").setAttribute("href", "#i-" + (KIND_SYMBOL[one.kind] || "file"));
      way.dataset.key = one.key;
      way.append(icon, words, state);
      way.addEventListener("click", () => open_item(one.key, false));
      const about = document.createElement("button");
      about.type = "button";
      about.className = "about";
      about.textContent = one.own ? "\u270e" : "\u2026";
      about.title = "Description" + (one.own || one.words ? ": " + (one.own || one.words) : "");
      about.setAttribute("aria-label", "Description of " + one.name);
      about.addEventListener("click", () => show_about(one, about));
      line.append(about);
      if (one.kind === "Images" || one.kind === "Videos") seen_tiles.observe(way);
    }
    line.prepend(way);
    return line;
  }));
  part("folder-items").hidden = !lines.length;
  part("folder-empty").hidden = lines.length > 0;
}

let about_item = null; // the file whose description is open
let about_from = null;

function show_about(one, from) {
  about_item = one;
  about_from = from;
  tell_where();
  part("folder-about").hidden = !one;
  if (!one) return;
  part("about-name").textContent = one.name;
  const present = cards.projects.find(card => card.number === cards.present);
  part("about-project").hidden = !present;
  part("about-project").title = present ? "Add this file to \"" + present.name + "\". It stays where it is." : "";
  part("about-seen").textContent = one.words ? "EREN sees: " + one.words : "EREN has not described this file.";
  part("about-words").value = one.own || "";
  part("about-words").focus();
}

part("folder-about").addEventListener("submit", async event => {
  event.preventDefault();
  const one = about_item;
  const words = part("about-words").value.trim();
  const mine = looked;
  const data = await ask_galaxy("describe", {item: one.key + " " + words});
  if (data === null || mine !== looked || !folder.length) return;
  part("folder-hint").textContent = data.told;
  if (data.told !== "Saved." && data.told !== "Your description was removed.") return;
  one.own = words;
  if (about_from && about_from.isConnected) {
    about_from.textContent = words ? "\u270e" : "\u2026";
    about_from.title = "Description" + (words || one.words ? ": " + (words || one.words) : "");
  }
  close_about();
});
part("about-open").addEventListener("click", () => open_item(about_item.key, false));
part("about-close").addEventListener("click", () => close_about());

function close_about() {
  const from = about_from;
  show_about(null, null);
  (from && from.isConnected ? from : part("folder")).focus({preventScroll: true});
}

function size_of(bytes) {
  for (const unit of ["bytes", "KB", "MB", "GB"]) {
    if (bytes < 1024 || unit === "GB") return (unit === "bytes" || bytes >= 100 ? Math.round(bytes) : bytes.toFixed(1)) + " " + unit;
    bytes /= 1024;
  }
}

async function ask_galaxy(what, content) { // returns the data, or null after it has told what is wrong
  const mine = session;
  let problem = "No connection to KYRON.";
  if (key === null) problem = "Not signed in. Press Enter in KYRON's window for a new link.";
  else try {
    const reply = await ask(what, content);
    if (mine !== session) return null;
    if (reply.status === 200) return reply.data;
    if (reply.status === 401) end(SESSION_ENDED);
    problem = reply.data.error;
  } catch {
    // the text above says it
  }
  if (folder.length && is_real(folder)) part("folder-hint").textContent = problem;
  return null;
}

async function look_into_folder() {
  const mine = looked += 1;
  const data = await ask_galaxy("knowledge", {open: folder_way.at(-1)});
  if (data === null || mine !== looked || !folder.length) return;
  if (!data.names.length) {
    show_lines([]);
    part("folder-why").textContent = "";
    part("folder-hint").textContent = "This folder is not there any more. Go back and open it again.";
    return;
  }
  const held = document.activeElement.closest("#folder-items button");
  shown_key = data.key;
  show_lines(data.lines);
  if (held) { // the keyboard stays at the same line, if it is still there
    const same = [...part("folder-items").querySelectorAll("button")].find(way => way.title === held.title);
    (same || part("folder")).focus({preventScroll: true});
  }
  const files = data.lines.filter(one => !one.folder).length;
  part("folder-show").hidden = !data.key;
  part("folder-make").hidden = data.key > 0 || !data.incomplete;
  part("folder-why").textContent = data.key ? "Put files into this folder with Explorer, and they are shown here."
    : data.incomplete ? "Its folder does not exist yet." : "The E workspace is not there now.";
  part("folder-hint").textContent = (data.total > data.lines.length ? "The first " + data.lines.length + " of " + data.total + " are shown."
    : files ? amount(files, "file") : data.lines.length ? "Select a folder to see what is in it." : data.key ? "Empty" : "No folder yet") + (data.unreadable ? " Something could not be read." : "");
}

function ask_again(item, question) { // before a program that EREN does not expect
  asked_item = item;
  part("folder-yes").hidden = part("folder-no").hidden = !item;
  if (item) part("folder-hint").textContent = question;
}

async function open_item(item, agreed) {
  const mine = looked;
  if (item !== shown_key) touched_item = item;
  tell_where();
  ask_again(0, "");
  part("folder-hint").textContent = "Opening...";
  const data = await ask_galaxy("open-item", {item: item + (agreed ? " yes" : "")});
  if (data === null || mine !== looked || !folder.length) return;
  if (data.ask) {
    ask_again(item, "Open it with " + data.ask + "?");
    part("folder-yes").focus();
  } else part("folder-hint").textContent = data.told;
}

function show_in_galaxy(where) { // EREN was asked for it in the conversation; an empty place is the whole galaxy
  show_tab("galaxy", TABS);
  go("learn");
  const names = where.split("/");
  const star = [...document.querySelectorAll(".star")].find(one => one.textContent.trim() === names.at(-1));
  if (star) star.click();
  else close_folder();
}

async function count_stars() {
  if (key === null || place !== "learn" || part("galaxy").hidden || document.hidden) return;
  const data = await ask_galaxy("stars", {show: "all"});
  if (data === null) return;
  counts = data;
  for (const star of document.querySelectorAll(".star")) {
    const name = star.textContent.trim();
    const number = LEADS[name] ? held_by(name) : counts[star.classList.contains("own") ? "References/" + name : name];
    if (number) star.dataset.count = number > 999 ? "999+" : number;
    else delete star.dataset.count;
  }
  tell_about(document.querySelector(".star[aria-pressed=true]"));
}

function held_by(name) { // how much one of the stars with a page of its own holds
  return {"EREN experience": lessons, Notes: jots.notes, Projects: cards.projects}[name]?.length ?? flash.cards.length;
}

function tell_about(star) { // the box below: what the chosen star is, and how much it holds
  if (!star) return;
  const name = star.textContent.trim();
  const own = star.classList.contains("own");
  const page = Boolean(LEADS[name]);
  const real = own || page || REAL.includes(name);
  const number = page ? held_by(name) : counts[own ? "References/" + name : name];
  part("galaxy-about").querySelector("b").textContent = name;
  part("galaxy-about").querySelector("p").textContent = star.dataset.about + (!real ? " Empty until this is connected."
    : number === undefined ? "" : number ? " " + amount(number, page ? {Notes: "note", Projects: "project"}[name] || "card" : "file") + "." : " Empty.");
  part("galaxy-about").querySelector(".soon").hidden = real;
}

part("folder-yes").addEventListener("click", () => open_item(asked_item, true));
part("folder-no").addEventListener("click", () => {
  ask_again(0, "");
  part("folder-hint").textContent = "Nothing was opened.";
  part("folder").focus({preventScroll: true});
});
part("folder-show").addEventListener("click", () => open_item(shown_key, false));
part("folder-make").addEventListener("click", async () => {
  part("folder-make").disabled = true;
  part("folder-hint").textContent = "Making the folders...";
  const data = await ask_galaxy("make-folders", {agreed: "yes"});
  part("folder-make").disabled = false;
  if (data === null || !folder.length) return;
  await look_into_folder();
  part("folder-hint").textContent = data.told;
  part("folder").focus({preventScroll: true});
});
document.addEventListener("visibilitychange", () => { // the user may have put files there with Explorer meanwhile
  if (document.hidden) return;
  count_stars();
  if (folder.length && is_real(folder) && !asked_item && !about_item) look_into_folder();
});

function open_folder(star) {
  const name = star.textContent.trim();
  const colour = Object.keys(COLOURS).find(one => star.classList.contains(one));
  part("folder").classList.remove(...Object.keys(COLOURS));
  part("folder").classList.add(colour);
  folder_star = star;
  part("folder").hidden = false;
  show_folder(star.classList.contains("own") ? ["References", name] : [name]);
  put_folder(near_star(star));
  part("folder").focus({preventScroll: true});
}

function close_folder() {
  if (!folder.length) return;
  folder = [];
  looked += 1;
  tell_where();
  part("folder").hidden = true;
  for (const star of document.querySelectorAll(".star")) star.setAttribute("aria-pressed", false);
  folder_star.focus({preventScroll: true});
}

function space() { // the galaxy, KYRON in its middle, and the smallest useful panel
  const [width, height] = [part("galaxy").clientWidth, part("galaxy").clientHeight];
  const heart = part("heart");
  const [x, y] = [parseFloat(heart.style.left), parseFloat(heart.style.top)];
  const [w, h] = [heart.offsetWidth / 2 + EDGE, heart.offsetHeight / 2 + EDGE];
  const least = {w: Math.min(260, width - 2 * EDGE), h: 140};
  return {width, height, least, left: x - w, right: x + w, top: y - h, bottom: y + h};
}

const covers = (box, all) => box.x < all.right && box.x + box.w > all.left
  && box.y < all.bottom && box.y + box.h > all.top;

function largest(all, at) { // the free field beside, above or below KYRON that suits the star best
  const fields = [
    {x: 0, y: 0, w: all.left, h: all.height}, {x: all.right, y: 0, w: all.width - all.right, h: all.height},
    {x: 0, y: 0, w: all.width, h: all.top}, {x: 0, y: all.bottom, w: all.width, h: all.height - all.bottom},
  ].map(field => ({x: field.x + EDGE, y: field.y + EDGE, w: field.w - 2 * EDGE, h: field.h - 2 * EDGE}));
  const worth = field => Math.min(field.w / 420, 1) * Math.min(field.h / 340, 1);
  const away = field => Math.hypot(Math.max(field.x - at.x, 0, at.x - field.x - field.w),
    Math.max(field.y - at.y, 0, at.y - field.y - field.h)) / 4000;
  return fields.reduce((best, field) => worth(field) - away(field) > worth(best) - away(best) ? field : best);
}

function near_star(star) { // beside it, else below or above it, so that the star stays visible where there is room
  const all = space();
  const at = {x: parseFloat(star.style.left), y: parseFloat(star.style.top)};
  const field = largest(all, at);
  const [far, high] = [star.offsetWidth / 2 + EDGE, star.offsetHeight / 2 + EDGE];
  const [left, right] = [at.x - far - field.x, field.x + field.w - at.x - far];
  const [above, below] = [at.y - high - field.y, field.y + field.h - at.y - high];
  const beside = Math.max(left, right) >= 340;
  const under = !beside && Math.max(above, below) >= 300;
  const w = Math.min(500, beside ? Math.max(left, right) : field.w);
  const h = Math.min(w < 420 ? 510 : 400, under ? Math.max(above, below) : field.h); // narrow: more rows of tiles
  const x = !beside ? at.x - w / 2 : right >= w ? at.x + far : at.x - far - w;
  const y = !under ? at.y - h / 2 : below >= h ? at.y + high : at.y - high - h;
  return {w, h, x: Math.max(field.x, Math.min(field.x + field.w - w, x)),
    y: Math.max(field.y, Math.min(field.y + field.h - h, y))};
}

function put_folder(box) { // the nearest place that leaves KYRON free
  const all = space();
  const w = Math.max(all.least.w, Math.min(all.width - 2 * EDGE, box.w));
  const h = Math.max(all.least.h, Math.min(all.height - 2 * EDGE, box.h));
  const inside = (x, y) => ({w, h, x: Math.max(EDGE, Math.min(all.width - EDGE - w, x)),
    y: Math.max(EDGE, Math.min(all.height - EDGE - h, y))});
  const wish = inside(box.x, box.y);
  const places = [wish, inside(all.left - w, wish.y), inside(all.right, wish.y), inside(wish.x, all.top - h),
    inside(wish.x, all.bottom)].filter(place => !covers(place, all));
  const far = place => Math.hypot(place.x - wish.x, place.y - wish.y);
  if (places.length) panel = places.reduce((best, place) => far(place) < far(best) ? place : best);
  else { // it is too large for every side
    const field = largest(all, {x: wish.x + w / 2, y: wish.y + h / 2});
    panel = {x: field.x, y: field.y, w: Math.min(w, field.w), h: Math.min(h, field.h)};
  }
  const style = part("folder").style;
  for (const [name, value] of [["left", panel.x], ["top", panel.y], ["width", panel.w], ["height", panel.h]]) {
    style.setProperty(name, value + "px");
  }
}

function keep_folder() { // after another window size or zoom
  if (folder.length) put_folder(panel);
}

function size_folder(w, h) { // the upper left corner stays; it ends at KYRON and at the edge
  const all = space();
  const box = {...panel, w: Math.max(all.least.w, Math.min(all.width - EDGE - panel.x, w)),
    h: Math.max(all.least.h, Math.min(all.height - EDGE - panel.y, h))};
  if (covers(box, all)) {
    if (panel.x + panel.w <= all.left) box.w = Math.min(box.w, all.left - panel.x);
    else if (panel.y + panel.h <= all.top) box.h = Math.min(box.h, all.top - panel.y);
  }
  put_folder(box);
}

function pull(handle, act) { // with mouse, pen or finger
  handle.addEventListener("pointerdown", event => {
    const button = event.target.closest("button");
    if (event.button || button && button !== handle && button !== part("folder-move")) return;
    const from = {...panel};
    const move = now => act(from, now.clientX - event.clientX, now.clientY - event.clientY);
    const end = () => {
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", end);
      handle.removeEventListener("pointercancel", end);
    };
    event.preventDefault();
    handle.setPointerCapture(event.pointerId);
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", end);
    handle.addEventListener("pointercancel", end);
  });
}

function by_keys(handle, act) {
  handle.addEventListener("keydown", event => {
    const way = {ArrowLeft: [-24, 0], ArrowRight: [24, 0], ArrowUp: [0, -24], ArrowDown: [0, 24]}[event.key];
    if (!way) return;
    event.preventDefault();
    act({...panel}, ...way);
  });
}

function show_as(list) {
  part("folder-items").classList.toggle("lines", list);
  part("folder-list").setAttribute("aria-pressed", list);
  part("folder-grid").setAttribute("aria-pressed", !list);
}

function resize_galaxy(size) {
  zoom = Math.max(0.7, Math.min(1.9, size));
  part("galaxy").style.setProperty("--zoom", zoom);
  draw();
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
for (const name of TABS) part("tab-" + name).addEventListener("click", () => show_tab(name, TABS));
part("to-galaxy").addEventListener("click", () => {
  show_tab("galaxy", TABS);
  go("learn");
});
part("nearer").addEventListener("click", () => resize_galaxy(zoom * 1.2));
part("farther").addEventListener("click", () => resize_galaxy(zoom / 1.2));
part("whole").addEventListener("click", () => resize_galaxy(1));
for (const star of document.querySelectorAll(".star")) star.addEventListener("click", () => {
  const leads = LEADS[star.textContent.trim()];
  if (leads) close_folder();
  for (const other of document.querySelectorAll(".star")) other.setAttribute("aria-pressed", other === star);
  tell_about(star);
  if (leads === "projects") go("projects");
  else if (leads) show_tab(leads, TABS);
  else open_folder(star);
});
part("folder-close").addEventListener("click", close_folder);
part("folder-back").addEventListener("click", () => {
  show_folder(folder.slice(0, -1), folder_way.slice(0, -1));
  if (part("folder-back").disabled) part("folder").focus({preventScroll: true});
});
part("folder-list").addEventListener("click", () => show_as(true));
part("folder-grid").addEventListener("click", () => show_as(false));
part("folder-size").addEventListener("click", () => {
  const field = largest(space(), {x: panel.x + panel.w / 2, y: panel.y + panel.h / 2});
  const wide = {x: field.x, y: field.y, w: Math.min(field.w, 760), h: Math.min(field.h, 620)};
  put_folder(panel.w * panel.h < wide.w * wide.h * 0.9 ? wide : near_star(folder_star));
});
const shift = (from, x, y) => put_folder({...from, x: from.x + x, y: from.y + y});
const stretch = (from, x, y) => size_folder(from.w + x, from.h + y);
pull(part("folder-head"), shift);
by_keys(part("folder-move"), shift);
pull(part("folder-grip"), stretch);
by_keys(part("folder-grip"), stretch);
part("flip").addEventListener("click", () => {
  const back = part("card-back").hidden;
  part("card-back").hidden = !back;
  part("card-front").hidden = back;
  part("flip").textContent = back ? "Show the front" : "Show the back";
});
part("tools").querySelector("button").addEventListener("click", () => part("text").focus()); // "Type"
part("news").addEventListener("click", () => talk(true));
part("back").addEventListener("click", () => talk(false));
part("eren-panel").addEventListener("click", () => talk(!document.body.classList.contains("open")));
for (const way of document.querySelectorAll("[data-go]")) way.addEventListener("click", () => {
  if (way.dataset.go !== "conversation") go(way.dataset.go);
  else talk(true);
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
  if (part("apps").open || part("alerts").open || part("projects").open || part("name-file").open || part("own-ways").open) return; // the window in front has the keyboard; the browser closes it with Escape
  if (event.ctrlKey && event.key.toLowerCase() === "k") {
    event.preventDefault();
    talk(!document.body.classList.contains("open"));
  } else if (event.altKey && !event.ctrlKey && !event.shiftKey && !event.metaKey && /^Digit[1-9]$/.test(event.code)) { // not the number block: Windows writes signs with it
    event.preventDefault();
    if (!event.repeat) send_way(Number(event.code[5]));
  } else if (event.key === "Escape") {
    if (hush()) return;
    if (place === "learn" && !document.body.classList.contains("open") && !part("galaxy").hidden) close_folder();
    talk(false);
    open_missions(false);
  } else if (!event.ctrlKey && !event.altKey && !event.metaKey && event.target !== part("text")) {
    if (PLACES[event.key - 1]) go(PLACES[event.key - 1]);
  }
});
// -- applications: what EREN may open without asking. Only KYRON decides and saves; the page shows its answer ------

const PRESENCE = {installed: "Installed", missing: "Not installed", invalid: "Cannot be used: not a proper program file",
  inaccessible: "Installed, but Windows denies access"};
let changing = false;

function show_apps({apps, note, usable, can_reset}) {
  part("app-why").textContent = note;
  part("app-problem").hidden = !note;
  part("app-problem").classList.toggle("problem", !usable);
  part("reset-apps").hidden = !can_reset;
  const focused = document.activeElement.dataset.app;
  part("app-list").replaceChildren(...apps.map(app => {
    const line = document.createElement("li");
    const name = document.createElement("b");
    const about = document.createElement("small");
    const button = document.createElement("button");
    name.textContent = app.name;
    about.textContent = PRESENCE[app.presence] || "Unknown";
    line.dataset.presence = app.presence;
    button.type = "button";
    button.dataset.app = app.id;
    button.setAttribute("role", "switch");
    button.setAttribute("aria-checked", app.on);
    button.setAttribute("aria-label", app.name + ": EREN may open it without asking");
    button.textContent = app.on ? "ON" : "OFF";
    button.disabled = !usable; // nothing can be saved now; the note above says why
    button.addEventListener("click", () => ask_apps(app.on ? "app-off" : "app-on", {app: app.id}));
    line.append(name, about, button);
    return line;
  }));
  if (focused) part("app-list").querySelector(`[data-app="${focused}"]`)?.focus();
}

async function ask_apps(what, content) {
  if (changing) return;
  changing = true;
  const mine = session;
  part("app-note").textContent = "";
  let problem = "";
  try {
    const reply = await ask(what, content);
    if (mine !== session) return;
    if (reply.status === 200) show_apps(reply.data);
    else if (reply.status === 401) {
      part("apps").close();
      end(SESSION_ENDED);
    } else {
      problem = reply.data.error;
      const now = await ask("apps", {show: "all"}); // what is wrong may be new
      if (mine === session && now.status === 200) show_apps(now.data);
    }
  } catch {
    problem = "No connection to KYRON. It is unknown whether the setting was changed.";
  } finally {
    changing = false;
  }
  part("app-note").textContent = problem;
}

part("show-apps").addEventListener("click", () => {
  part("app-list").replaceChildren();
  part("app-problem").hidden = true;
  part("apps").showModal();
  if (key === null) part("app-note").textContent = "Not signed in. Press Enter in KYRON's window for a new link.";
  else ask_apps("apps", {show: "all"});
});
part("reset-apps").addEventListener("click", () => ask_apps("apps-reset", {everything: "off"}));
part("close-apps").addEventListener("click", () => part("apps").close());

// -- how busy the computer is: KYRON measures only while somebody looks at it -----------------------------------------

const MEASURE_SECONDS = 5;
let measuring = false;

async function measure() {
  const looks = () => place === "system" && !document.hidden;
  if (measuring || key === null || !looks()) return;
  measuring = true;
  const mine = session;
  let reply = null;
  try {
    reply = await ask("system", {show: "all"});
  } catch {
    // KYRON does not answer; then nothing is known
  }
  measuring = false;
  if (mine !== session) return;
  if (reply !== null && reply.status === 401) end(SESSION_ENDED);
  show_values(reply !== null && reply.status === 200 ? reply.data : {});
  if (looks()) {
    const data = await ask_home("computer network");
    if (mine === session && data !== null && data.network) show_network(data.network);
  }
}

function show_values(values) {
  for (const ring of part("rings").children) {
    const share = values[ring.dataset.value];
    const known = Number.isInteger(share);
    ring.querySelector("small").textContent = known ? share + "%" : "Not available";
    ring.querySelector(".share").setAttribute("stroke-dasharray", (known ? share : 0) + " 100");
  }
}

setInterval(measure, MEASURE_SECONDS * 1000);
document.addEventListener("visibilitychange", measure);

// -- missions: the last ones at the side of Home, and all that KYRON has kept in a panel of their own ---------------------

const RESULT = {done: "Done", failed: "Failed", stopped: "Stopped", unknown: "Not certain", running: "Running", waiting: "Waiting"};
const FEED = 10;
let missions = {now: null, waiting: [], ended: []};
let missions_seen = 0; // the page asks again only when something has changed
let missions_asked = 0;
let mission_kind = "all";

function steps_are(step) { // "Step 2 of 3", or nothing
  const [, at, all] = /^(?:Step|File) (\d+) of (\d+)$/.exec(step) || [0, 0, 0];
  part("mission-step").textContent = step ? step + "." : "No steps now.";
  part("mission-progress").textContent = step ? (at - 1) + " of " + all + (step.startsWith("File") ? " files are done." : " steps are done.") : "Nothing to measure now.";
  part("mission-share").setAttribute("stroke-dasharray", (step ? Math.round((at - 1) / all * 100) : 0) + " 100");
}

function moment(seconds) {
  const when = new Date(seconds * 1000);
  const today = when.toDateString() === new Date().toDateString();
  return when.toLocaleString("en-GB", {...(today ? {} : {day: "2-digit", month: "short"}), hour: "2-digit", minute: "2-digit"});
}

function show_missions() {
  part("mission-now").textContent = missions.now ? missions.now.what + "." : "Nothing is running.";
  part("mission-next").textContent = missions.waiting.length ? missions.waiting.map(one => one.what).join(", ") + "." : "Nothing is waiting.";
  part("feed").replaceChildren(...missions.ended.slice(0, FEED).map(one => mission_line(one, false)));
  part("no-missions").textContent = "Nothing has been done yet.";
  part("no-missions").hidden = missions.ended.length > 0;
  part("feed").hidden = !missions.ended.length;
  const kind = one => one.result === "unknown" ? "failed" : one.result;
  const lines = missions.ended.filter(one => mission_kind === "all" || kind(one) === mission_kind).map(one => mission_line(one, true));
  part("mission-list").replaceChildren(...lines);
  part("none-like-that").hidden = lines.length > 0;
  for (const button of part("mission-kinds").children) button.setAttribute("aria-pressed", button.dataset.kind === mission_kind);
}

function mission_line(one, all) { // all: with everything that is known about it
  const line = document.createElement("li");
  const result = document.createElement("b");
  const time = document.createElement("small");
  const what = document.createElement("span");
  line.dataset.result = one.result;
  result.textContent = RESULT[one.result] || "Not certain";
  time.textContent = moment(one.began);
  what.textContent = one.what;
  line.append(result, time, what);
  if (all) {
    const more = [];
    if (one.took !== null) more.push(one.took < 1 ? "Took less than a second." : "Took " + Math.round(one.took) + (Math.round(one.took) === 1 ? " second." : " seconds."));
    if (one.steps.length > 1) one.steps.forEach((step, at) => more.push("Step " + (at + 1) + ": " + (RESULT[step] || "Not certain").toLowerCase() + "."));
    if (one.reason) more.push(one.reason);
    const details = document.createElement("p");
    details.textContent = more.join(" ");
    line.append(details);
  }
  return line;
}

async function ask_missions() {
  const mine = session;
  const number = missions_asked += 1;
  let problem = "No connection to KYRON.";
  try {
    const reply = await ask("missions", {show: "all"});
    if (mine !== session || number !== missions_asked) return; // a newer question has the newer answer
    if (reply.status === 200) {
      missions = reply.data;
      part("missions-problem").textContent = "";
      show_missions();
      return;
    }
    if (reply.status === 401) {
      part("all-missions").close();
      end(SESSION_ENDED);
      return;
    }
    problem = reply.data.error;
  } catch {
    // the text above says it
  }
  if (mine === session) part("missions-problem").textContent = problem;
}

part("more-missions").addEventListener("click", () => {
  part("all-missions").showModal();
  if (key === null) part("missions-problem").textContent = "Not signed in. Press Enter in KYRON's window for a new link.";
  else ask_missions();
});
part("close-all-missions").addEventListener("click", () => part("all-missions").close());
for (const button of part("mission-kinds").children) button.addEventListener("click", () => {
  mission_kind = button.dataset.kind;
  show_missions();
});

// -- health: KYRON looks at itself, only when the user wants it ---------------------------------------------------------

const HEALTH = {ok: "Everything is fine", warning: "Please look", problem: "Problem found", skipped: "Not complete"};
const STATE = {ok: "OK", warning: "Warning", problem: "Problem", skipped: "Not checked"};
let health_seen = 0;
let health_asked = 0;

function show_health(health) {
  const [short, long] = part("health-fact").querySelectorAll("b, small");
  const at = health.at === null ? "" : "Checked " + moment(health.at);
  short.textContent = health.running ? "Checking" : HEALTH[health.state] || "Not checked";
  long.textContent = health.running ? "This can take a while" : at || "Press Check health";
  part("health-now").textContent = health.running ? "Checking. If the AI model has to be loaded first, this can take up to three minutes."
    : health.at === null ? "Not checked yet." : (HEALTH[health.state] || "Not checked") + ". " + at + ".";
  part("check-health").disabled = health.running;
  part("health-list").replaceChildren(...health.rows.map(row => {
    const line = document.createElement("li");
    const state = document.createElement("b");
    const name = document.createElement("small");
    const words = document.createElement("span");
    line.dataset.state = row.state;
    state.textContent = row.name;
    name.textContent = STATE[row.state] || "Not checked";
    words.textContent = row.words + (row.help ? " " + row.help : "");
    line.append(state, name, words);
    return line;
  }));
}

async function ask_health(what) { // "show" only looks at the last result, "check" begins a new check
  const mine = session;
  const number = health_asked += 1;
  let problem = "No connection to KYRON.";
  try {
    const reply = await ask("health", {do: what});
    if (mine !== session || number !== health_asked) return;
    if (reply.status === 200) {
      show_health(reply.data);
      return;
    }
    if (reply.status === 401) {
      part("health").close();
      end(SESSION_ENDED);
      return;
    }
    problem = reply.data.error;
  } catch {
    // the text above says it
  }
  if (mine === session) part("health-now").textContent = problem;
}

part("show-health").addEventListener("click", () => {
  part("health").showModal();
  if (key === null) part("health-now").textContent = "Not signed in. Press Enter in KYRON's window for a new link.";
  else ask_health("check");
});
part("check-health").addEventListener("click", () => ask_health("check"));
part("close-health").addEventListener("click", () => part("health").close());

// -- EREN's experience: the cards of what it has learned ------------------------------------------------------------------

let experience_seen = 0;
let experience_asked = 0;
let lesson = 0; // the number of the card that is shown
let turned = false; // whether its back is shown
let adding = false; // whether the form is for a new card
const WAYS = ["flip", "further", "worked", "failed", "correct", "outdated", "rejected", "delete"]; // the buttons of a card

function show_experience(data) {
  lessons = data.cards;
  const numbers = data.numbers;
  for (const list of [part("learned-numbers"), part("library")]) {
    const [first, second] = list.querySelectorAll("dd");
    first.textContent = numbers.verified || "None yet";
    second.textContent = numbers.review || "None yet";
  }
  [...part("learned-totals").querySelectorAll("dd")].forEach((place, at) => {
    place.textContent = [numbers.cards, numbers.verified, numbers.workflows, numbers.review][at];
  });
  const count = name => lessons.filter(one => one.category === name).length;
  options(part("learned-category"), [["", "All categories"], ...data.categories.map(name => [name, name + (count(name) ? " (" + count(name) + ")" : ", empty")])]);
  options(part("lesson-category"), [["", "Choose by itself"], ...data.categories.filter(name => name !== "Your words").map(name => [name, name])]);
  count_stars();
  if (adding) list_lessons();
  else if (!lessons.some(one => one.number === lesson)) choose_lesson(0);
  else show_lesson();
  show_library();
}

function options(select, all) { // keeps what is chosen
  const chosen = select.value;
  select.replaceChildren(...all.map(([value, text]) => new Option(text, value)));
  select.value = all.some(one => one[0] === chosen) ? chosen : "";
}

function show_library() { // without a card there is only the example, or the form for the first one
  const some = lessons.length > 0 || adding;
  part("experience").hidden = !some;
  part("flashcards").querySelector(".r-cards").hidden = some;
}

function list_lessons() {
  const words = part("learned-find").value.trim().toLowerCase();
  const state = part("learned-state").value;
  const category = part("learned-category").value;
  const fits = lessons.filter(one => (!state || one.state === state) && (!category || one.category === category)
    && [one.title, ...one.rows.map(row => row[1])].some(text => text.toLowerCase().includes(words)));
  part("learned-list").replaceChildren(...fits.map(one => {
    const line = document.createElement("li");
    const way = document.createElement("button");
    const name = document.createElement("b");
    const about = document.createElement("small");
    way.type = "button";
    way.dataset.state = one.state;
    way.setAttribute("aria-pressed", one.number === lesson && !adding);
    name.textContent = one.title;
    about.textContent = one.label + ", " + one.category + (one.workflow ? ", workflow" : "") + ", " + moment(one.changed);
    way.append(name, about);
    way.addEventListener("click", () => {
      choose_lesson(one.number);
      part("experience").classList.add("chosen");
      if (part("lesson-back").getClientRects().length) part("lesson-back").focus();
    });
    line.append(way);
    return line;
  }));
  part("learned-none").hidden = fits.length > 0;
}

function choose_lesson(number) { // 0: the newest one, and in a small window the list
  if (!number) part("experience").classList.remove("chosen");
  lesson = number || (lessons.length ? lessons[0].number : 0);
  turned = adding = false;
  part("lesson-form").hidden = true;
  part("lesson-told").textContent = "";
  ask_delete(false);
  show_lesson();
}

function show_lesson() {
  list_lessons();
  const one = lessons.find(card => card.number === lesson);
  if (!one || adding) return;
  const problem = one.kind !== "words";
  part("lesson-title").textContent = one.title;
  part("lesson-state").textContent = one.label;
  part("lesson-state").dataset.state = one.state;
  part("lesson-state").hidden = part("lesson-card").hidden = part("lesson-ways").hidden = false;
  part("lesson-front").textContent = one.front;
  part("lesson-front").hidden = turned;
  part("lesson-rows").hidden = !turned;
  part("lesson-flip").textContent = turned ? "Show the front" : "Show the back";
  if (part("lesson-yes").hidden) {
    for (const name of ["worked", "failed"]) part("lesson-" + name).hidden = !problem; // of the user's words, EREN sees it itself
    part("lesson-further").hidden = !problem || one.state === "verified" || one.state === "rejected";
    for (const name of ["outdated", "rejected"]) part("lesson-" + name).hidden = one.state === name;
  }
  part("lesson-rows").replaceChildren(...one.rows.map(([name, text]) => {
    const row = document.createElement("div");
    row.append(document.createElement("dt"), document.createElement("dd"));
    row.firstChild.textContent = name;
    row.lastChild.textContent = text;
    return row;
  }));
  part("lesson-history").replaceChildren(...one.history.map(([when, what]) => {
    const line = document.createElement("li");
    line.append(document.createElement("time"), document.createElement("span"));
    line.firstChild.textContent = moment(when);
    line.lastChild.textContent = what;
    return line;
  }));
}

function ask_delete(asks) {
  for (const name of WAYS) part("lesson-" + name).hidden = asks;
  for (const name of ["yes", "no"]) part("lesson-" + name).hidden = !asks;
}

async function ask_experience(what) { // "show", or a change such as "delete 12"; returns what KYRON has told, or null
  const mine = session;
  const number = experience_asked += 1;
  let problem = "No connection to KYRON.";
  if (key === null) problem = "Not signed in. Press Enter in KYRON's window for a new link.";
  else try {
    const reply = await ask("experience", {do: what});
    if (mine !== session) return null;
    if (reply.status === 200) {
      if (number === experience_asked) show_experience(reply.data);
      else if (what !== "show") ask_experience("show"); // another answer may be older than this change
      return reply.data.told || "";
    }
    if (reply.status === 401) {
      end(SESSION_ENDED);
      return null;
    }
    problem = reply.data.error;
  } catch {
    // the text above says it
  }
  if (mine === session) part("lesson-told").textContent = problem;
  return null;
}

function open_form(one) { // null: for a new card
  adding = one === null;
  const words = one !== null && one.kind === "words";
  const fields = one === null ? {problem: "", cause: "", solution: "", category: ""} : one.fields;
  for (const name of ["problem", "cause", "category"]) {
    part("lesson-" + name).hidden = part("lesson-form").querySelector(`[for=lesson-${name}]`).hidden = words;
  }
  for (const name of ["problem", "cause", "solution"]) part("lesson-" + name).value = fields[name];
  part("lesson-category").value = words ? "" : fields.category;
  part("lesson-told").textContent = "";
  part("lesson-form").hidden = false;
  if (adding) {
    part("lesson-title").textContent = "New card";
    part("lesson-state").hidden = part("lesson-card").hidden = part("lesson-ways").hidden = true;
    part("lesson-history").replaceChildren();
    part("experience").classList.add("chosen");
    list_lessons();
    show_library();
  }
  part(words ? "lesson-solution" : "lesson-problem").focus();
}

function close_form() {
  const was = adding;
  part("lesson-form").hidden = true;
  if (was) {
    choose_lesson(0);
    show_library();
    [...document.querySelectorAll(".add-card")].find(way => way.getClientRects().length)?.focus();
  } else part("lesson-correct").focus();
}

for (const name of ["find", "state", "category"]) part("learned-" + name).addEventListener(name === "find" ? "input" : "change", list_lessons);
for (const way of document.querySelectorAll(".add-card")) way.addEventListener("click", () => open_form(null));
part("lesson-back").addEventListener("click", () => {
  if (adding) close_form();
  part("experience").classList.remove("chosen");
  part("learned-find").focus();
});
part("lesson-flip").addEventListener("click", () => {
  turned = !turned;
  show_lesson();
});
part("lesson-further").addEventListener("click", () => { // the answer and its questions belong into the conversation
  const number = lesson;
  talk(true);
  send("look further with card " + number);
});
part("lesson-correct").addEventListener("click", () => open_form(lessons.find(one => one.number === lesson)));
part("lesson-cancel").addEventListener("click", close_form);
part("lesson-form").addEventListener("submit", async event => {
  event.preventDefault();
  const number = adding ? 0 : lesson;
  const words = !adding && lessons.find(one => one.number === number).kind === "words";
  const fields = Object.fromEntries((words ? ["solution"] : ["problem", "cause", "solution", "category"]).map(name => [name, part("lesson-" + name).value.trim()]));
  const told = await ask_experience((number ? "correct " + number : "add") + " " + JSON.stringify(fields));
  if (told === null || number !== (adding ? 0 : lesson)) return;
  if (told.startsWith("Saved.") || told.startsWith("I have kept")) close_form();
  part("lesson-told").textContent = told;
});
for (const name of ["worked", "failed", "outdated", "rejected"]) part("lesson-" + name).addEventListener("click", async () => {
  const number = lesson;
  part("lesson-form").hidden = true;
  const told = await ask_experience(name + " " + number);
  if (told !== null && number === lesson) part("lesson-told").textContent = told;
});
part("lesson-delete").addEventListener("click", () => {
  part("lesson-form").hidden = true;
  part("lesson-told").textContent = "Delete this card? EREN will not know this any more.";
  ask_delete(true);
  part("lesson-no").focus();
});
part("lesson-no").addEventListener("click", () => {
  part("lesson-told").textContent = "";
  ask_delete(false);
  show_lesson();
  part("lesson-delete").focus();
});
part("lesson-yes").addEventListener("click", async () => {
  const number = lesson;
  const told = await ask_experience("delete " + number);
  if (told === null) return;
  if (number === lesson) choose_lesson(0);
  part("lesson-told").textContent = told;
  (lessons.length ? part("learned-find") : part("tab-flashcards")).focus();
});

// -- notifications: KYRON keeps them; the page shows the list, the number of unread ones, and short pop-ups --------------

const LEVEL = {critical: "Critical", warning: "Warning", information: "Information"};
const POP_SECONDS = 8; // a critical one stays until the user closes it
let alerts = {notes: [], quiet: false, problem: ""};
let alert_kind = "all";
let popping = Promise.resolve();
let popped = 0; // the newest one that has popped up

function news_of(news, first) { // first: the page has just come, so only what is critical is worth a pop-up
  part("unread").textContent = news.unread > 99 ? "99+" : news.unread;
  part("unread").hidden = !news.unread;
  part("bell").setAttribute("aria-label", news.unread ? "Notifications, " + news.unread + " unread" : "Notifications");
  part("bell").classList.toggle("still", news.quiet);
  const since = told;
  told = Math.max(told, news.newest);
  if (told > since) popping = popping.then(() => pop_new(since, first)); // one after the other, so that none comes twice
  else if (part("alerts").open) ask_alerts("notes", {show: "all"});
}

async function pop_new(since, first) {
  const now = await ask_alerts("notes", {show: "all"});
  if (now === null) return;
  for (const note of now.notes.slice().reverse()) {
    if (note.number <= Math.max(since, popped) || note.read) continue;
    if (note.level === "critical" || (note.level === "warning" && !now.quiet && mode !== "gaming" && mode !== "creation" && !first)) {
      popped = note.number;
      pop(note);
    }
  }
}

function alert_line(note, kind) {
  const line = document.createElement(kind);
  const level = document.createElement("b");
  const about = document.createElement("small");
  const words = document.createElement("span");
  line.dataset.level = note.level;
  line.classList.toggle("unseen-yet", !note.read);
  level.textContent = LEVEL[note.level] || "Notification";
  const time = new Date(note.time * 1000).toLocaleString("en-GB", {day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit"});
  about.textContent = note.source + ", " + time + (note.read ? "" : ", unread");
  words.textContent = note.text;
  line.append(level, about, words);
  return line;
}

function pop(note) {
  const box = alert_line(note, "div");
  const close = document.createElement("button");
  box.setAttribute("role", note.level === "critical" ? "alert" : "status");
  close.type = "button";
  close.textContent = "Close";
  close.addEventListener("click", () => box.remove());
  box.append(close);
  part("pops").append(box);
  if (note.level !== "critical") setTimeout(() => box.remove(), POP_SECONDS * 1000);
}

function show_alerts() {
  const fits = note => alert_kind === "all" || (alert_kind === "unread" ? !note.read : note.level === alert_kind);
  const lines = alerts.notes.filter(fits).map(note => alert_line(note, "li"));
  part("alert-list").replaceChildren(...lines);
  part("no-alerts").hidden = lines.length > 0;
  part("alerts-problem").textContent = alerts.problem;
  for (const button of part("alert-kinds").children) button.setAttribute("aria-pressed", button.dataset.kind === alert_kind);
  part("quiet-mode").setAttribute("aria-checked", alerts.quiet);
  part("quiet-mode").textContent = "Quiet Mode: " + (alerts.quiet ? "ON" : "OFF");
  part("read-alerts").disabled = !alerts.notes.some(note => !note.read);
  part("clear-alerts").disabled = !alerts.notes.some(note => note.level !== "critical");
  part("clear-critical").disabled = !alerts.notes.some(note => note.level === "critical");
}

async function ask_alerts(what, content) { // returns what KYRON keeps now, or null
  const mine = session;
  let problem = "No connection to KYRON.";
  try {
    const reply = await ask(what, content);
    if (mine !== session) return null;
    if (reply.status === 200) {
      alerts = reply.data;
      show_alerts();
      return alerts;
    }
    if (reply.status === 401) {
      part("alerts").close();
      end(SESSION_ENDED);
      return null;
    }
    problem = reply.data.error;
  } catch {
    // the text above says it
  }
  part("alerts-problem").textContent = problem;
  return null;
}

const newest = () => alerts.notes.length ? alerts.notes[0].number : 0; // only what the user can see is marked or removed
part("bell").addEventListener("click", () => {
  part("sure").hidden = true;
  part("alerts").showModal();
  if (key === null) part("alerts-problem").textContent = "Not signed in. Press Enter in KYRON's window for a new link.";
  else ask_alerts("notes", {show: "all"});
});
part("close-alerts").addEventListener("click", () => part("alerts").close());
for (const button of part("alert-kinds").children) button.addEventListener("click", () => {
  alert_kind = button.dataset.kind;
  show_alerts();
});
part("spoken-alerts").addEventListener("click", async () => {
  const mine = session;
  open_speech();
  try {
    const reply = await ask("speaks-alerts", {mode: speaks_alerts ? "off" : "on"});
    if (mine !== session) return;
    if (reply.status === 200) {
      speaks_alerts = reply.data.speaks;
      aloud_is();
    }
    part("alerts-problem").textContent = reply.status === 200 ? reply.data.problem : reply.data.error;
  } catch {
    part("alerts-problem").textContent = "No connection to KYRON.";
  }
});
part("quiet-mode").addEventListener("click", () => ask_alerts("quiet", {mode: alerts.quiet ? "off" : "on"}));
part("read-alerts").addEventListener("click", () => ask_alerts("notes-read", {up_to: newest()}));
part("clear-alerts").addEventListener("click", () => ask_alerts("notes-clear", {up_to: newest()}));
part("clear-critical").addEventListener("click", () => {
  part("sure").hidden = false;
  part("sure-no").focus();
});
part("sure-no").addEventListener("click", () => {
  part("sure").hidden = true;
  part("close-alerts").focus();
});
part("sure-yes").addEventListener("click", async () => {
  part("sure").hidden = true;
  part("pops").replaceChildren();
  await ask_alerts("notes-clear-critical", {up_to: newest()});
  part("close-alerts").focus();
});

// -- Develop: the user's code projects. KYRON gives numbers for what it shows; the page never sends the way to a file.
// The editor is foreign code in a locked frame: it gets the text of a file and gives it back, and knows nothing else.

const files_open = new Map(); // number: {name, way, mark, dirty, fixed, saving, again, close}
const frame_waits = []; // for the editor, until it is ready
let projects = [];
let file_now = null;
let line_now = 1;
let folder_now = 0; // where a new file goes
let folder_name = "";
let frame_ready = false;
let note_act = null;
const run_told = new Set(); // so that a closed output does not come back by itself

async function ask_code(what) { // returns the data; also when it could not be done, with the "problem"
  const mine = session;
  if (key === null) return {problem: "Not signed in. Press Enter in KYRON's window for a new link."};
  try {
    const reply = await ask("code", {do: what});
    if (mine !== session) return {problem: "KYRON was started again. Please try once more."};
    if (reply.status === 200) return reply.data;
    if (reply.status === 401) end(SESSION_ENDED);
    return {problem: reply.data.error};
  } catch {
    return {problem: "No connection to KYRON. Your text is still here."};
  }
}

function icon_of(name) {
  const icon = part("wide").firstElementChild.cloneNode(true);
  icon.querySelector("use").setAttribute("href", "#i-" + name);
  return icon;
}

function button_of(text, icon, act) {
  const button = document.createElement("button");
  const words = document.createElement("span");
  button.type = "button";
  words.textContent = button.title = text;
  button.append(icon_of(icon), words);
  button.addEventListener("click", act);
  return button;
}

function code_note(text, label = "", act = null) { // one line over the text, with one way out at most
  part("code-note").hidden = !text;
  part("code-note").querySelector("p").textContent = text;
  part("note-act").hidden = !act;
  part("note-act").textContent = label;
  note_act = act;
}

function to_editor(content) {
  if (frame_ready) part("code-frame").contentWindow.postMessage(content, "*"); // only the text of a file the user has opened
  else frame_waits.push(content);
}

async function open_code() { // when Develop is opened for the first time, and once more after a new start of KYRON
  if (place !== "develop" || key === null || code_seen) return;
  code_seen = true;
  tell_place();
  if (!part("code-frame").getAttribute("src")) part("code-frame").src = "/editor/"; // before the first file: it takes a moment
  show_projects(await ask_code("show"));
  ask_results(false);
}

let shown_line = null; // the last wish of EREN to show a line, as a number
let was_running = false;

let news_waits = 0; // questions about something that has just happened; a quicker answer to another question tells it as well

async function ask_results(live) { // live: something has just happened, and it is no old news for a new page
  if (live) news_waits += 1;
  const data = await ask_code("results");
  const waited = news_waits > 0;
  if (live) news_waits -= 1;
  live = live || waited;
  if (!data.run) return;
  const {run, git, show, program, touched} = data;
  await renew_files(touched || {number: 0, keys: []}, live);
  if (live && shown_line !== null && show.number !== shown_line && show.key || live && shown_line === null && show.number) {
    if (place !== "develop") go("develop");
    open_file(show.key, show.line);
  }
  shown_line = show.number;
  show_run(run, live);
  show_problems(run);
  show_git(git);
  show_program(program);
}

// -- a program that EREN has written: it runs only in its lock, and gets copies of files that the user chooses ----

const MOST_FILE = 64 * 1024 * 1024; // bytes of one file
let program_now = 0; // the number of its main.py

function show_program({name, does = [], step = "", working = false, version = 0, versions = 0, files = 0, key: number = 0, ours = true, front = ""}) {
  if (number !== program_now) part("program-told").textContent = "";
  program_now = number;
  part("program-none").hidden = Boolean(name || step);
  part("program-name").hidden = !name;
  part("program-name").textContent = name;
  part("program-version").textContent = number ? "Version " + version + (versions > 1 ? " of " + versions : "") : "";
  part("program-step").hidden = !step;
  part("program-step").textContent = step ? step + " …" : "";
  part("program-does").replaceChildren(...does.map(words => {
    const line = document.createElement("li");
    line.textContent = words;
    return line;
  }));
  part("program-ways").hidden = !number;
  part("give-files").hidden = !ours; // a project of the user has its own files already
  part("program-front").textContent = front && number && !(ours && front === "main.py") ? "In front: " + front : "";
  part("give-files").textContent = files ? "Give it files (" + files + ")" : "Give it files";
  for (const button of part("program-ways").querySelectorAll("button")) button.disabled = working;
  part("program-back").disabled = working || version < 2;
}

part("give-files").addEventListener("click", () => part("given").click());
part("given").addEventListener("change", async () => {
  const chosen = [...part("given").files], number = program_now, mine = session;
  part("given").value = "";
  const told = part("program-told");
  let done = 0;
  for (const file of chosen) {
    told.textContent = "Copying " + (done + 1) + " of " + chosen.length + " …";
    let problem = "";
    if (file.size > MOST_FILE) problem = "it is larger than 64 MB.";
    else {
      try {
        const reply = await fetch("/api/give", {
          method: "POST", headers: {"Content-Type": "application/octet-stream", "X-KYRON-Key": key}, body: new Blob([number + " " + file.name + "\n", file]),
          cache: "no-store", credentials: "omit", redirect: "error",
        });
        const data = await reply.json();
        problem = data.problem || data.error || "";
      } catch {
        problem = "KYRON did not take it.";
      }
    }
    if (mine !== session) return;
    if (problem) {
      told.textContent = done + " of " + chosen.length + " files copied. \"" + file.name + "\" was not: " + problem;
      return;
    }
    done += 1;
  }
  if (done) told.textContent = (done === 1 ? "1 file" : done + " files") + " copied into the folder \"files\" of the program. Now press Run. Your originals stay as they are.";
});
part("program-folder").addEventListener("click", async () => { if (program_now) part("program-told").textContent = (await ask_code("program folder")).problem || ""; });
part("program-back").addEventListener("click", async () => {
  if (!program_now) return;
  const data = await ask_code("program back");
  part("program-told").textContent = data.problem || data.told || "";
});

const ENDED = {well: "ended well", error: "ended with an error", stopped: "stopped", "too long": "took too long and was stopped"};

function show_run(run, live) {
  if (live && run.running && !was_running) part("code-output").hidden = false;
  if (live && !was_running && !run.running && run.what && run.ended && !run_told.has(run.what + run.name + run.seconds)) part("code-output").hidden = false; // it was over before the page heard of it
  if (run.ended) run_told.add(run.what + run.name + run.seconds);
  was_running = run.running;
  const button = part("run-file");
  button.querySelector("span").textContent = run.running ? "Stop" : "Run";
  button.title = run.running ? "Stop your program" : "Run this Python file";
  if (run.running) button.dataset.stop = "";
  else delete button.dataset.stop;
  code_ways();
  if (!run.what) { // another project
    part("code-output").hidden = true;
    part("tests-said").textContent = "Not run yet.";
    return;
  }
  part("output-name").textContent = run.what === "TEST" ? "Tests" : run.name;
  part("output-state").dataset.ended = run.ended;
  part("output-state").textContent = run.running ? "running for " + Math.round(run.seconds) + " seconds" : (run.what === "TEST" && run.tests.failed ? "found something" : ENDED[run.ended] || "") + " after " + Math.max(0.1, run.seconds).toFixed(1) + " seconds";
  const page = part("output-text"), at_end = page.scrollHeight - page.scrollTop - page.clientHeight < 40;
  page.textContent = run.output || (run.running ? "" : "It has written nothing.");
  if (at_end) page.scrollTop = page.scrollHeight;
  if (run.what === "TEST" && !run.running) {
    const {passed = 0, failed = 0, skipped = 0} = run.tests;
    part("tests-said").textContent = passed + failed + skipped ? passed + " passed, " + failed + " failed" + (skipped ? ", " + skipped + " left out" : "") : "No result. The output shows why.";
  }
}

function show_problems(run) {
  part("problems-said").textContent = run.running ? "Your program is running." : !run.checked ? "Not checked yet." : run.problems.length ? "" : "None found. Only running and testing shows whether it does the right thing.";
  part("problems-said").hidden = !run.running && run.problems.length > 0;
  part("problem-list").replaceChildren(...(run.running ? [] : run.problems).map(one => {
    const line = document.createElement("li"), button = document.createElement("button"), where = document.createElement("b"), words = document.createElement("span");
    button.type = "button";
    where.textContent = one.name + (one.line ? ", line " + one.line : "");
    words.textContent = one.text;
    button.append(where, words);
    button.disabled = !one.key;
    button.addEventListener("click", () => open_file(one.key, one.line));
    line.append(button);
    return line;
  }));
}

function show_git(git) {
  part("git-said").textContent = !projects.length ? "No project is open." : !git.there ? "This project has no Git repository."
    : "Branch " + git.branch + ". " + (git.count ? git.count + (git.count === 1 ? " change:" : " changes:") : "Nothing has changed.");
  part("git-changes").replaceChildren(...(git.changes || []).map(one => {
    const line = document.createElement("li"), way = document.createElement("span"), how = document.createElement("small");
    way.textContent = way.title = one.way;
    how.textContent = one.how;
    line.append(way, how);
    return line;
  }));
  const commits = git.commits || [];
  part("commits-said").hidden = commits.length > 0;
  part("commits").replaceChildren(...commits.map(words => {
    const line = document.createElement("li");
    line.textContent = line.title = words;
    return line;
  }));
}

async function start_code(what, number, agreed = false) { // "run" with a file, "test" with the project
  const one = files_open.get(file_now);
  if (one && one.dirty) {
    code_note(one.name + " is not saved. Only the saved text is run.", "Save and go on", () => {
      one.then = () => start_code(what, number, agreed);
      save_file(file_now);
    });
    return;
  }
  const data = await ask_code(what + " " + number + (agreed ? " yes" : ""));
  if (data.ask) code_note(data.ask, "Yes, run it", () => start_code(what, number, true));
  else code_note(data.problem || "");
}

function show_projects(data) { // returns whether it worked
  if (data.problem) {
    if (part("projects").open) part("projects-problem").textContent = data.problem;
    else code_note(data.problem);
    if (!data.projects) return false;
  } else part("projects-problem").textContent = "";
  const before = projects[0] && projects[0].key;
  projects = data.projects;
  const now = projects[0];
  part("project-now").textContent = now ? now.name : "Choose a project";
  part("project-side").textContent = now ? now.name : "No project is open.";
  part("new-file").disabled = !now;
  part("no-project").hidden = !!now;
  part("project-list").replaceChildren(...projects.map(one => {
    const line = document.createElement("li"), use = document.createElement("button"), forget = document.createElement("button");
    const name = document.createElement("b"), where = document.createElement("small");
    name.textContent = one.name;
    where.textContent = one.folder;
    use.type = forget.type = "button";
    use.append(name, where);
    use.addEventListener("click", async () => {
      if (show_projects(await ask_code("project " + one.key))) part("projects").close();
    });
    forget.textContent = "Take off the list";
    forget.title = "The folder itself stays as it is";
    forget.addEventListener("click", async () => show_projects(await ask_code("forget " + one.key)));
    line.append(use, forget);
    return line;
  }));
  show_recent(data.recent);
  if (code_seen && (now && now.key) !== before) ask_results(false);
  if (!now) part("tree").replaceChildren();
  else if (now.key !== before || !part("tree").childElementCount) show_tree();
  code_ways();
  return true;
}

function show_recent(recent) {
  part("no-recent").hidden = recent.length > 0;
  part("recent-files").replaceChildren(...recent.slice(0, 5).map(one => {
    const line = document.createElement("li");
    line.append(button_of(label_of(one), "file", () => open_file(one.key)));
    line.firstChild.title = one.way;
    line.firstChild.dataset.file = one.key;
    return line;
  }));
  mark_file();
}

function show_tree() {
  folder_now = projects[0].key;
  folder_name = projects[0].name;
  fill_folder(part("tree"), projects[0].key);
}

async function fill_folder(list, number) {
  const data = await ask_code("folder " + number);
  if (data.problem) {
    code_note(data.problem);
    return;
  }
  list.replaceChildren(...data.lines.map(one => {
    const line = document.createElement("li");
    if (!one.folder) {
      line.append(button_of(one.name, "file", () => open_file(one.key)));
      line.firstChild.dataset.file = one.key;
      return line;
    }
    const button = button_of(one.name, "projects", () => {
      const inner = line.querySelector("ul");
      folder_now = one.key;
      folder_name = one.name;
      button.setAttribute("aria-expanded", !inner);
      if (inner) {
        inner.remove();
        return;
      }
      line.append(document.createElement("ul"));
      line.lastChild.dataset.folder = one.key;
      fill_folder(line.lastChild, one.key);
    });
    button.setAttribute("aria-expanded", false);
    line.append(button);
    return line;
  }));
  if (data.more || !data.lines.length) {
    const more = document.createElement("small");
    more.textContent = data.more ? "There is more than can be shown here." : "Nothing here yet.";
    list.append(more);
  }
  mark_file();
}

function mark_file() {
  for (const one of document.querySelectorAll("#tree [data-file], #recent-files [data-file]")) one.setAttribute("aria-current", Number(one.dataset.file) === file_now);
}

async function open_file(number, line = 0) {
  const known = files_open.get(number);
  if (known && known.dirty) { // what was typed here counts
    choose_file(number);
    if (line) to_editor({do: "go", key: number, line});
    return;
  }
  const data = await ask_code("open " + number);
  if (data.problem) {
    code_note(data.problem);
    return;
  }
  if (files_open.get(number)?.dirty) return; // typed while KYRON was reading
  code_note(data.fixed);
  files_open.set(number, {name: data.name, way: data.way, mark: data.mark, dirty: false, fixed: data.fixed !== "", saving: false, again: false});
  to_editor({do: "open", key: number, name: data.name, text: data.text, fixed: data.fixed !== "", line});
  file_now = number;
  line_now = line || 1;
  show_files();
  now_in_front(number);
}

function keyboard_to_editor() { // only when the editor is ready: a frame that is still loading takes the keyboard and loses it
  if (place !== "develop" || document.body.classList.contains("open") || document.querySelector("dialog[open]")) return;
  part("code-frame").blur();
  part("code-frame").focus();
  to_editor({do: "focus"});
}

let telling_front = false;

async function now_in_front(number) { // so that EREN knows what the user looks at, and to which project it belongs
  if (telling_front) return; // one after the other: a message that overtakes another would name the wrong file; the last choice counts
  telling_front = true;
  try {
    for (let told = null; number !== null && number !== told; number = file_now) {
      told = number;
      const data = await ask_code("now " + number);
      if (!data.problem && number === file_now && data.projects) show_projects(data);
    }
  } finally {
    telling_front = false;
  }
}

// -- recording with OBS --

let record_news = 0; // the last change that KYRON has told
let record_asked = 0; // counts the questions, so that an older answer changes nothing
let record_shown = 0;
let record = null; // what KYRON has told last
let record_at = 0; // and when
let record_yes = ""; // what the next press on "start" allows
let record_waits = false;
let record_was_on = false;
let record_lines = ""; // what the lists show: they are drawn again only when that changes, because a redrawn button loses the press
let record_told = ""; // what the last press has led to
let record_before = null; // two sizes of the file make the data a second
const RECORD_SECONDS = 1.5;
const clock_of = milliseconds => {
  const seconds = Math.floor(milliseconds / 1000), rest = String(seconds % 60).padStart(2, "0");
  return seconds < 3600 ? Math.floor(seconds / 60) + ":" + rest : Math.floor(seconds / 3600) + ":" + String(Math.floor(seconds % 3600 / 60)).padStart(2, "0") + ":" + rest;
};
const records = () => record !== null && record.status !== null && record.status.active;

async function ask_record(what) {
  const mine = record_asked += 1;
  const data = await ask_home("record " + what);
  if (data !== null && mine > record_shown && "recordings" in data) {
    record_shown = mine;
    record = data;
    record_at = performance.now();
    show_record();
  }
  return data;
}

async function do_record(what) {
  if (record_waits) return;
  record_waits = true;
  record_yes = "";
  record_told = /^(start |for |without)/.test(what) ? "Please wait. Opening OBS can take half a minute." : "";
  show_record();
  const data = await ask_record(what);
  record_waits = false;
  record_yes = data?.ask ?? "";
  record_told = data === null ? "KYRON did not answer. Please look at OBS." : data.told;
  show_record();
}

function show_record() {
  if (record === null) return;
  const {status, marks} = record, on = records(), paused = on && status.paused;
  const told = (name, words, low = false) => {
    part(name).textContent = words;
    part(name).title = words;
    part(name).toggleAttribute("data-low", low);
  };
  document.body.dataset.recording = paused ? "paused" : on ? "on" : "";
  if (on) record_yes = ""; // it was started with the key of OBS meanwhile
  const ready = !on && record.ready, naming = record_yes === "name";
  if (on && !record_was_on) hush(); // nothing that EREN still says shall be in the recording
  record_was_on = on;
  told("rec-state", paused ? "Paused" : on ? "Recording" : status !== null ? "Ready" : record.problem ? "Please look at OBS" : "Not connected");
  told("rec-size", on ? size_of(status.size) : "None");
  told("rec-project", record.project || "None");
  told("rec-scene", status !== null && status.scene || "None");
  told("rec-shape", status !== null && status.width ? status.width + " x " + status.height : "None");
  told("rec-free", status !== null && status.free !== null ? size_of(status.free) + " free" : "None");
  const none = "Not measured";
  told("rec-cpu", status === null || status.processor === null ? none : status.processor.toFixed(1) + " %");
  told("rec-ram", status === null || status.memory === null ? none : size_of(status.memory));
  told("rec-room", status === null || status.free === null ? none : size_of(status.free), status !== null && status.free !== null && status.free < 10 * 1024 ** 3);
  told("rec-lost", !on || status.lost === null ? none : status.lost + (status.pictures ? " (" + (100 * status.lost / status.pictures).toFixed(1) + " %)" : ""), on && status.lost > 0);
  told("rec-fps", status === null || status.rate === null ? none : status.rate.toFixed(0));
  if (!on || paused) record_before = null;
  else if (record_before === null || status.milliseconds < record_before.at) record_before = {at: status.milliseconds, size: status.size, rate: ""};
  else if (status.milliseconds - record_before.at >= 1000) record_before = {at: status.milliseconds, size: status.size, rate: size_of(Math.max(0, status.size - record_before.size) * 1000 / (status.milliseconds - record_before.at))};
  told("rec-rate", record_before?.rate || none);
  told("rec-next", on ? "Stop when you are done" : naming ? "Name the project" : record_yes ? "Please confirm" : record.problem ? "OBS needs you" : ready ? "Press " + (record.keys.start || "Start") + " to start" : status !== null ? "Get ready to record" : record.open ? "Connect OBS Studio" : "Open OBS Studio");
  part("rec-told").textContent = record_told || (status !== null ? "OBS Studio is connected." : "OBS Studio is not connected.");
  part("rec-no-picture").textContent = mode === "gaming" ? "It is off in Gaming Mode." : status !== null ? "It comes in a moment." : "OBS Studio is not connected.";
  if (status === null || mode === "gaming") drop_preview();
  told("rec-hint", record.problem || (on ? [record.keys.stop && record.keys.stop + " ends it.", record.keys.mark && record.keys.mark + " sets a mark."].filter(Boolean).join(" ") : ready ? (record.keys.stream ? "Careful: " + record.keys.stream + " starts a live stream in OBS." : "It works in every program, also in a game.") : naming ? "Write it under Marks, or record without one." : record_yes ? "Press again for yes." : status !== null ? "OBS records what its scene shows." : "EREN can do it for you."));
  const start = record_waits ? "Please wait" : on ? "Stop recording" : naming ? "Write the name" : record_yes ? "Yes" : ready ? "Start recording" : "Get ready";
  part("rec-start").querySelector("span").textContent = start;
  part("rec-main").querySelector("span").textContent = record_waits ? "Wait" : on ? "Stop" : naming ? "Name" : record_yes ? "Yes" : ready ? "Start" : "Get ready";
  part("rec-main").setAttribute("aria-label", start);
  for (const name of ["rec-start", "rec-main"]) part(name).disabled = record_waits;
  part("rec-pause").querySelector("span").textContent = ready ? "Cancel" : paused ? "Go on" : "Pause";
  for (const name of ["rec-pause", "rec-flag", "rec-mark", "rec-private"]) part(name).disabled = record_waits || !on && !(ready && name === "rec-pause");
  part("rec-mark").textContent = naming ? "Use this name" : "Mark this";
  part("rec-note").placeholder = naming ? "Name of the project" : "Note for the mark, if you want one";
  part("rec-note").setAttribute("aria-label", naming ? "Name of the project" : "Note for the mark");
  if (naming) for (const name of ["rec-mark", "rec-private"]) part(name).disabled = record_waits;
  const is_private = marks.filter(one => one.kind !== "mark").at(-1)?.kind === "private";
  part("rec-private").textContent = naming ? "Without a project" : is_private ? "Private end" : "Private from here";
  part("rec-private").dataset.what = naming ? "without" : is_private ? "public" : "private";
  tick_record();
  const lines = JSON.stringify([marks, record.recordings]);
  if (lines === record_lines) return;
  record_lines = lines;
  renew("rec-marks", marks.map(one => {
    const line = made("li", "", {"data-kind": one.kind});
    line.append(made("b", clock_of(one.at)), made("span", one.kind === "private" ? "Private from here" : one.kind === "public" ? "Private end" : one.note || "Mark", {title: one.note}));
    return line;
  }).reverse());
  part("rec-no-marks").hidden = marks.length > 0;
  renew("rec-list", record.recordings.map(one => {
    const line = made("li"), day = new Date(one.started).toLocaleString("en-GB", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
    const more = [clock_of(one.milliseconds), one.found ? size_of(one.size) : "file not found", one.marks ? amount(one.marks, "mark") : "", one.name ? "" : one.project].filter(Boolean).join(", ");
    const words = one.name ? one.name + ": " + more : day + ": " + more;
    line.append(made("span", words, {title: words + " (" + day + ")"}));
    if (one.found) {
      const way = made("button", "Folder", {class: "small", "data-at": String(one.number), "aria-label": "Open the folder of the recording of " + day});
      way.addEventListener("click", () => do_record("folder " + one.number));
      line.append(way);
    }
    return line;
  }));
  part("rec-none").hidden = record.recordings.length > 0;
}

function tick_record() { // the time goes on between two answers of KYRON
  const on = records(), paused = on && record.status.paused;
  const time = on ? clock_of(record.status.milliseconds + (paused ? 0 : Math.min(performance.now() - record_at, 10000))) : "";
  part("rec-time").textContent = time || "None";
  part("rec-sign").hidden = !on;
  part("rec-sign").toggleAttribute("data-paused", paused);
  part("rec-sign").textContent = on ? (paused ? "Paused " : "Recording ") + time : "";
}

let preview_waits = false;

function drop_preview() {
  document.querySelector("#rec-screen canvas")?.remove();
}

async function show_preview() { // what OBS shows now, only while somebody looks at it
  if (preview_waits || document.hidden || key === null || place !== "record" || mode === "gaming" || !record?.status) return;
  preview_waits = true;
  try {
    const reply = await fetch("/api/picture", {method: "POST", headers: {"Content-Type": "application/json", "X-KYRON-Key": key}, body: JSON.stringify({key: 0})});
    const data = reply.status === 200 ? await reply.blob() : null;
    if (!data?.size || !record?.status) return;
    const small = await createImageBitmap(data);
    let canvas = document.querySelector("#rec-screen canvas");
    if (canvas === null) {
      canvas = made("canvas", "", {role: "img", "aria-label": "What OBS shows now"});
      part("rec-screen").append(canvas);
    }
    if (canvas.width !== small.width || canvas.height !== small.height) [canvas.width, canvas.height] = [small.width, small.height];
    canvas.getContext("2d").drawImage(small, 0, 0);
    small.close();
  } catch { // the next one comes soon
  } finally {
    preview_waits = false;
  }
}
setInterval(show_preview, 700);

function press_record() {
  if (record_yes === "name") {
    part("rec-note").focus();
    return;
  }
  do_record(records() ? "stop" : record_yes ? "start " + record_yes : "start");
}

function press_mark() {
  const note = part("rec-note").value.trim();
  if (record_yes === "name") {
    if (note) do_record("for " + note);
    part("rec-note").value = "";
    return;
  }
  part("rec-note").value = "";
  do_record(note ? "mark " + note : "mark");
}
part("rec-start").addEventListener("click", press_record);
part("rec-main").addEventListener("click", press_record);
part("rec-pause").addEventListener("click", () => do_record(!records() ? "cancel" : record.status.paused ? "go on" : "pause"));
part("rec-flag").addEventListener("click", press_mark);
part("rec-mark").addEventListener("click", press_mark);
part("rec-note").addEventListener("keydown", event => { if (event.key === "Enter" && !event.isComposing && !part("rec-mark").disabled) press_mark(); });
part("rec-private").addEventListener("click", () => do_record(part("rec-private").dataset.what));
setInterval(tick_record, 500);
setInterval(() => { if (!document.hidden && key !== null && !record_waits && place === "record") ask_record("show"); }, RECORD_SECONDS * 1000);
setInterval(() => { if (!document.hidden && key !== null && !record_waits && place !== "record" && records()) ask_record("show"); }, 5000);

// -- storage, startup apps and the network of this computer --

let computer_news = 0; // the last change that KYRON has told
let computer_asked = 0; // counts the questions, so that an older answer changes nothing
let computer_shown = 0;
let sure_of_start = 0; // the startup app that is switched with the next press
const LEVELS = {internet: "Connected", limited: "Limited", local: "Only the local network", none: "Not connected"};

async function ask_computer(what) {
  const mine = computer_asked += 1;
  const data = await ask_home("computer " + what);
  if (data !== null && mine > computer_shown) {
    computer_shown = mine;
    show_computer(data);
  }
  return data;
}

async function do_computer(what) {
  sure_of_start = 0;
  const data = await ask_computer(what);
  part("computer-told").textContent = data === null ? "KYRON did not answer. Please try again." : data.told;
}

function show_network(network) {
  part("net-level").textContent = LEVELS[network.level] || "Not known";
  const speed = network.speed >= 1e9 ? network.speed / 1e9 + " Gbit a second" : Math.round(network.speed / 1e6) + " Mbit a second";
  part("net-kind").textContent = network.kind ? (network.kind === "cable" ? "Cable" : "Wi-Fi") + (network.speed ? ", " + speed : "") : "None";
  for (const [name, bytes] of [["net-down", network.down], ["net-up", network.up]]) part(name).textContent = bytes === null ? "Not measured" : size_of(bytes) + " a second";
}

let starts = []; // the startup apps, as shown last

function show_starts() {
  renew("startup-apps", starts.map(one => {
    const line = made("li", "", {"data-on": one.on});
    line.append(made("span", one.name, {title: one.name}));
    if (one.own) {
      const way = made("button", sure_of_start === one.key ? "Press again" : one.on ? "Switch off" : "Switch on", {class: "small", "data-at": one.key, "aria-label": (one.on ? "Switch off " : "Switch on ") + one.name});
      way.addEventListener("click", () => {
        if (sure_of_start === one.key) do_computer((one.on ? "off " : "on ") + one.key);
        else {
          sure_of_start = one.key;
          show_starts();
        }
      });
      line.append(made("small", one.on ? "On" : "Off"), way);
    } else line.append(made("small", one.on ? "On, for all users or from the Store" : "Off"));
    return line;
  }));
  part("no-startup").hidden = starts.length > 0;
}

function show_computer(data) {
  if (data.network) show_network(data.network);
  starts = data.apps;
  show_starts();
  const drives = part("drives");
  drives.replaceChildren(...data.drives.map(one => {
    const line = document.createElement("li");
    line.toggleAttribute("data-low", one.low);
    line.style.setProperty("--part", Math.round(100 * (one.total - one.free) / one.total) + "%");
    line.append(made("b", "Drive " + one.letter), made("span", size_of(one.free) + " of " + size_of(one.total) + " free"), document.createElement("i"));
    return line;
  }));
  drives.hidden = !data.drives.length;
  part("pc-storage").textContent = data.drives.length ? size_of(data.drives.reduce((sum, one) => sum + one.total, 0)) + " in " + amount(data.drives.length, "drive") : "Not known";
  const places = data.places.length ? data.places : [{name: "Folders", size: null}];
  part("known-places").replaceChildren(...places.map(one => {
    const line = document.createElement("div");
    line.append(made("dt", one.name), made("dd", one.size === null ? data.measuring ? "Measuring ..." : "Not measured" : (one.whole ? "" : "more than ") + size_of(one.size)));
    return line;
  }));
  const temporary = data.places.find(one => one.name === "Temporary files");
  part("temporary-files").textContent = temporary && temporary.size !== null ? size_of(temporary.size) : "Not measured";
  part("measure-places").disabled = data.measuring;
  part("measure-places").textContent = data.measuring ? "Measuring ..." : "Measure folders";
}
let details_asked = 0; // counts the questions, so that an older answer changes nothing
let details_shown = 0;
let sure_of_plan = ""; // the power plan that is used with the next press
const day_named = day => day ? new Date(day + "T00:00").toLocaleDateString("en-GB", {day: "numeric", month: "short", year: "numeric"}) : "Not known";

async function ask_details(what) {
  const mine = details_asked += 1;
  const data = await ask_home("details " + what);
  if (data !== null && mine > details_shown && "windows" in data) {
    details_shown = mine;
    show_details(data);
  }
  return data;
}

async function do_details(what) {
  sure_of_plan = "";
  const data = await ask_details(what);
  part("computer-told").textContent = data === null ? "KYRON did not answer. Please try again." : data.told;
}

function show_details(data) {
  const told = (name, words, low = false) => {
    part(name).textContent = words || "Not known";
    part(name).title = words || "";
    part(name).toggleAttribute("data-low", low);
  };
  for (const name of ["windows", "processor", "graphics", "board", "display"]) told("pc-" + name, data[name]);
  told("pc-memory", data.memory && Math.round(data.memory / 1024 ** 3) + " GB");
  const hours = Math.floor(data.running / 3600);
  told("pc-running", data.running !== null && (hours >= 48 ? amount(Math.floor(hours / 24), "day") : hours ? amount(hours, "hour") : "Under an hour"));
  told("pc-restart", data.restart === null ? "" : data.restart ? "Restart needed" : "No restart", data.restart === true);
  part("pc-updated").textContent = data.updated ? "Last " + day_named(data.updated) : "Windows updates";
  told("pc-last-update", data.updated && day_named(data.updated));
  told("pc-needs-restart", data.restart === null ? "" : data.restart ? "Yes" : "No", data.restart === true);
  const health = {good: "On", poor: "Needs attention", off: "Off"};
  told("pc-firewall", health[data.firewall], data.firewall !== "good" && data.firewall !== "");
  told("pc-antivirus", health[data.antivirus], data.antivirus !== "good" && data.antivirus !== "");
  const states = [data.firewall, data.antivirus];
  told("pc-safe", states.includes("") ? "" : states.every(one => one === "good") ? "Both on" : "Please look", states.some(one => one === "poor" || one === "off"));
  for (const kind of ["graphics", "chipset", "audio", "network"]) {
    const driver = data.drivers.find(one => one.kind.toLowerCase() === kind);
    told("driver-" + kind, driver && driver.version + (driver.made ? ", " + day_named(driver.made) : ""));
    if (driver) part("driver-" + kind).title = driver.name + ", " + part("driver-" + kind).textContent;
  }
  told("pc-problems", data.problems === null ? "" : data.problems ? String(data.problems) : "None", data.problems > 0);
  const minutes = number => number === null ? "" : number === 0 ? "Never" : "After " + amount(number, "minute");
  for (const name of ["screen", "sleep", "hibernate"]) told("power-" + name, minutes(data.power[name]));
  told("power-plan", data.power.plans.find(one => one.active)?.name);
  show_plans(data.power.plans);
  part("plan-line").hidden = data.power.plans.length > 0; // the list says it already
  told("pc-bin", data.recycle_bin === null ? "" : data.recycle_bin ? size_of(data.recycle_bin) : "Empty");
  told("pc-logs", data.logs !== null && size_of(data.logs));
  told("pc-backup", data.backup ? day_named(data.backup) : "None found");
  part("pc-next-backup").textContent = "When you say so";
}

function show_plans(plans) {
  renew("power-plans", plans.map((one, at) => {
    const line = made("li", "", {"data-on": one.active});
    line.append(made("span", one.name, {title: one.name}));
    if (one.active) line.append(made("small", "On"));
    else {
      const way = made("button", sure_of_plan === one.name ? "Press again" : "Use", {class: "small", "data-at": one.name, "aria-label": "Use the power plan " + one.name});
      way.addEventListener("click", () => {
        if (sure_of_plan === one.name) do_details("use " + at);
        else {
          sure_of_plan = one.name;
          show_plans(plans);
        }
      });
      line.append(way);
    }
    return line;
  }));
}
for (const way of document.querySelectorAll("[data-tool]")) way.addEventListener("click", () => do_details("open " + way.dataset.tool));
part("measure-places").addEventListener("click", () => do_computer("measure"));
for (const way of document.querySelectorAll("[data-page]")) way.addEventListener("click", () => do_computer("page " + way.dataset.page));

// -- the user's own flashcards: only the user says whether they knew one --

let flash_news = 0; // the last change that KYRON has told
let flash = {cards: [], queue: [], removed: []};
let flash_asked = 0; // counts the questions, so that an older answer changes nothing
let flash_shown = 0;
let flash_line = []; // the cards that are asked now, by their numbers
let flash_chosen = 0; // the card in the form, or 0 for a new one

async function ask_flash(what) {
  const mine = flash_asked += 1;
  const data = await ask_home("cards " + what);
  if (data !== null && mine > flash_shown) {
    flash_shown = mine;
    flash = {cards: data.cards, queue: data.queue, removed: data.removed};
    show_flash();
  }
  return data;
}

async function do_flash(what) { // returns whether it worked
  const data = await ask_flash(what);
  part("fc-told").textContent = data === null ? "KYRON did not answer. Please try again." : data.told;
  part("fc-told").toggleAttribute("data-problem", data === null || Boolean(data.problem));
  return data !== null && !data.problem;
}

function show_flash() {
  const topics = [...new Set(flash.cards.map(one => one.topic).filter(Boolean))].sort();
  const topic = topics.includes(part("fc-topic").value) ? part("fc-topic").value : "";
  part("fc-topic").replaceChildren(made("option", "All topics", {value: ""}), ...topics.map(one => made("option", one, {value: one})));
  part("fc-topic").value = topic;
  const words = part("fc-find").value.trim().toLowerCase();
  const shown = flash.cards.filter(one => (!topic || one.topic === topic) && (!words || (one.front + " " + one.back + " " + one.topic).toLowerCase().includes(words)));
  renew("fc-list", shown.map(one => {
    const line = document.createElement("li");
    line.toggleAttribute("data-due", one.due);
    const way = made("button", one.front, {"data-at": one.number, title: one.front, "aria-pressed": one.number === flash_chosen});
    way.append(made("small", [one.topic, one.due ? "Due today" : "Comes back on " + new Date(one.day + "T00:00").toLocaleDateString("en-GB", {day: "numeric", month: "short"})].filter(Boolean).join(", ")));
    way.addEventListener("click", () => choose_flash(one.number));
    line.append(way);
    return line;
  }));
  part("fc-none").hidden = shown.length > 0;
  part("fc-none").textContent = flash.cards.length ? "No card fits." : "None yet. Tell EREN: \"make a flashcard: question? Answer: ...\"";
  part("fc-total").textContent = flash.cards.length || "None yet";
  part("fc-due").textContent = flash.queue.length || "None";
  renew("fc-removed", flash.removed.map(one => {
    const line = document.createElement("li");
    const back = made("button", "Bring back", {class: "small", "data-at": one.number, "aria-label": "Bring back " + one.front});
    back.addEventListener("click", () => do_flash("back " + one.number));
    line.append(made("span", one.front, {title: one.front}), back);
    return line;
  }));
  part("fc-no-removed").hidden = flash.removed.length > 0;
  if (flash_chosen && !flash.cards.some(one => one.number === flash_chosen)) choose_flash(0);
  const fits = one => !topic || one.topic === topic;
  const due = flash.queue.filter(number => flash.cards.some(one => one.number === number && fits(one)));
  const kept = flash_line.filter(number => due.includes(number));
  const now = kept[0];
  flash_line = [...kept, ...due.filter(number => !kept.includes(number))];
  if (flash_line[0] !== asked_flash || now === undefined) ask_card();
  else write_card(flash.cards.find(one => one.number === asked_flash)); // its words may be others now
  part("fc-at").textContent = flash_line.length ? flash_line.length + " due" : "";
}

let asked_flash = 0; // the card that is asked now

function ask_card() { // the front of the next card
  const card = flash.cards.find(one => one.number === flash_line[0]);
  asked_flash = card ? card.number : 0;
  for (const name of ["fc-card", "fc-ways"]) part(name).hidden = !card;
  part("fc-done").hidden = Boolean(card);
  if (!card) return;
  write_card(card);
  turn_card(false);
}

function write_card(card) {
  part("fc-about").textContent = card.topic;
  part("fc-front").textContent = card.front;
  part("fc-back").textContent = card.back;
}

function turn_card(back) {
  part("fc-back").hidden = part("fc-knew").hidden = part("fc-missed").hidden = !back;
  part("fc-show").hidden = back;
}

async function judge_card(word) {
  const number = asked_flash;
  turn_card(false);
  if (await do_flash(word + " " + number)) part("fc-show").focus({preventScroll: true});
}

function choose_flash(number) { // into the form
  const card = flash.cards.find(one => one.number === number);
  flash_chosen = card ? number : 0;
  part("fc-title").textContent = card ? "Change this card" : "New card";
  part("fc-question").value = card ? card.front : "";
  part("fc-answer").value = card ? card.back : "";
  part("fc-subject").value = card ? card.topic : part("fc-topic").value;
  part("fc-remove").hidden = !card;
  for (const way of part("fc-list").querySelectorAll("button")) way.setAttribute("aria-pressed", way.dataset.at === String(flash_chosen));
}

part("fc-new").addEventListener("click", () => {
  choose_flash(0);
  part("fc-question").focus();
});
part("fc-form").addEventListener("submit", async event => {
  event.preventDefault();
  const card = {front: part("fc-question").value, back: part("fc-answer").value, topic: part("fc-subject").value};
  if (flash_chosen) card.number = flash_chosen;
  if (await do_flash((flash_chosen ? "change " : "add ") + JSON.stringify(card)) && !flash_chosen) {
    choose_flash(0);
    part("fc-subject").value = card.topic; // mostly the next one is about the same
    part("fc-question").focus();
  }
});
part("fc-remove").addEventListener("click", () => do_flash("remove " + flash_chosen));
part("fc-show").addEventListener("click", () => { turn_card(true); part("fc-knew").focus({preventScroll: true}); });
part("fc-knew").addEventListener("click", () => judge_card("knew"));
part("fc-missed").addEventListener("click", () => judge_card("missed"));
part("fc-skip").addEventListener("click", () => { flash_line.push(flash_line.shift()); ask_card(); });
part("fc-topic").addEventListener("change", show_flash);
part("fc-find").addEventListener("input", show_flash);

// -- the user's notes: normal text files; KYRON keeps every text before a change --

let jots_news = 0; // the last change that KYRON has told
let jots = {notes: [], collections: [], removed: []};
let jot = null; // the open note, as KYRON has it
let jots_asked = 0; // counts the questions, so that an older answer changes nothing
let jots_shown = 0;
let jot_found = null; // the numbers of the notes that fit the search, or null
let jot_only = 0; // the collection that is shown alone, or 0
let sure_of_jot = ""; // what is removed with the next press
const jot_dirty = () => jot !== null && part("jot-text").value !== jot.text;

async function ask_jots(what) { // returns the answer, or null
  const mine = jots_asked += 1;
  const data = await ask_home("notes " + what);
  if (data !== null && mine > jots_shown) {
    jots_shown = mine;
    jots = {notes: data.notes, collections: data.collections, removed: data.removed};
    show_jots();
  }
  return data;
}

function tell_jot(words, problem = false) {
  part("jot-told").textContent = words;
  part("jot-told").toggleAttribute("data-problem", problem);
}

async function do_jot(what) { // something that the user does; the answer can hold the note that is open then
  sure_of_jot = "";
  const data = await ask_jots(what);
  if (data === null) tell_jot("KYRON did not answer. Please try again.", true);
  else {
    if ("open" in data) show_jot(data.open);
    tell_jot(data.told, Boolean(data.problem));
  }
  return data !== null && !data.problem;
}

function show_jot(one) { // null: none is open
  const same = one !== null && jot !== null && jot.key === one.key;
  jot = one;
  for (const name of ["jot-title", "jot-text", "jot-ways"]) part(name).hidden = one === null;
  part("jot-empty").hidden = one !== null;
  if (one !== null) {
    part("jot-title").value = one.title;
    if (!same || part("jot-text").value !== one.text) part("jot-text").value = one.text;
  }
  jot_state();
  show_jots();
  tell_where();
}

function jot_state() {
  if (jot_dirty()) addEventListener("beforeunload", ask_before_leaving);
  else removeEventListener("beforeunload", ask_before_leaving);
  part("jot-save").disabled = !jot_dirty();
  part("jot-undo").disabled = jot === null || jot.versions < 2 || jot_dirty();
  part("jot-remove").textContent = sure_of_jot === "note" ? "Press again" : "Remove";
}

async function save_jot() { // returns whether nothing is left to save
  if (!jot_dirty()) return true;
  const text = part("jot-text").value;
  const key = jot.key;
  const data = await ask_jots("save " + JSON.stringify({key, mark: jot.mark, text}));
  if (jot === null || jot.key !== key) return true;
  if (data === null || data.problem) {
    tell_jot(data === null ? "KYRON did not answer, so this is not saved. Your text is still here." : data.told, true);
    return false;
  }
  jot = data.open; // what was typed meanwhile stays
  jot_state();
  tell_jot(jot_dirty() ? "" : "Saved.");
  return true;
}

async function open_jot(key) {
  if (jot !== null && jot.key === key && jot_dirty()) return;
  if (await save_jot()) await do_jot("open " + key);
}

async function renew_jots() { // EREN or another page has changed something
  await ask_jots("show");
  if (jot === null) return;
  const now = jots.notes.find(one => one.key === jot.key);
  if (!now && jots.notes.length < 500) {
    if (jot_dirty()) tell_jot("This note was removed. Your text is still here.", true);
    else show_jot(null);
  } else if (now && now.changed !== jot.changed) {
    if (jot_dirty()) tell_jot("This note was changed meanwhile. Your text is still here, but not saved.", true);
    else {
      const data = await ask_jots("open " + jot.key);
      if (data !== null && data.open && jot !== null && jot.key === data.open.key && !jot_dirty()) show_jot(data.open);
    }
  }
}

function jot_line(one, at) {
  const line = document.createElement("li");
  const way = made("button", one.title, {"data-at": at + one.key, title: one.title, "aria-pressed": jot !== null && jot.key === one.key});
  way.addEventListener("click", () => {
    show_tab("notes", TABS);
    go("learn");
    open_jot(one.key);
  });
  line.append(way);
  return line;
}

function show_jots() {
  const chosen = jots.collections.find(one => one.number === jot_only);
  if (!chosen) jot_only = 0;
  let shown = chosen ? jots.notes.filter(one => chosen.notes.includes(one.key)) : jots.notes;
  if (jot_found !== null) shown = jot_found.map(key => shown.find(one => one.key === key)).filter(Boolean);
  part("jot-only").hidden = !chosen;
  if (chosen) part("jot-only").firstElementChild.textContent = "Collection: " + chosen.name;
  const lines = shown.map(one => {
    const line = jot_line(one, "note");
    line.firstElementChild.append(made("small", day_of(one.changed) + (one.begins ? ", " + one.begins : "")));
    return line;
  });
  if (chosen && jot_found === null) chosen.files.forEach((file, at) => {
    const line = document.createElement("li");
    const way = made("button", file.name, {"data-at": "file" + at, title: file.name});
    way.append(made("small", file.key ? "File in the galaxy" : "File, not there now"));
    way.disabled = !file.key;
    way.addEventListener("click", async () => {
      const data = await ask_galaxy("open-item", {item: String(file.key)});
      tell_jot(data === null ? "This is not possible now." : data.ask ? "Please open this file in the galaxy, because it needs your yes to its program." : data.told);
    });
    line.append(way);
    lines.push(line);
  });
  renew("jot-list", lines);
  part("jot-none").hidden = lines.length > 0;
  part("jot-none").textContent = jot_found !== null ? "No note fits." : chosen ? "This collection is still empty." : "None yet. Tell EREN: \"write this down: ...\"";
  const related = jot === null ? [] : jot.related.map(key => jots.notes.find(one => one.key === key)).filter(Boolean);
  renew("jot-related", related.map(one => jot_line(one, "near")));
  part("jot-no-related").hidden = related.length > 0;
  renew("jot-collections", jots.collections.map(one => {
    const line = document.createElement("li");
    if (jot !== null) {
      const box = made("input", "", {type: "checkbox", "data-at": "in" + one.number, "aria-label": "The open note is in " + one.name});
      box.checked = one.notes.includes(jot.key);
      box.addEventListener("change", async () => { if (await save_jot()) do_jot(box.checked ? "collect " + jot.key + " " + one.name : "out " + jot.key + " " + one.number); });
      line.append(box);
    }
    const name = made("button", one.name + " (" + (one.notes.length + one.files.length) + ")", {class: "name", "data-at": "show" + one.number, title: "Show only this collection"});
    name.addEventListener("click", () => { jot_only = one.number; jot_found = null; part("jot-find").value = ""; show_jots(); });
    const away = made("button", sure_of_jot === "collection" + one.number ? "Press again" : "Remove", {class: "small", "data-at": "away" + one.number, "aria-label": "Remove the collection " + one.name});
    away.addEventListener("click", () => {
      if (sure_of_jot === "collection" + one.number) do_jot("forget " + one.number);
      else {
        sure_of_jot = "collection" + one.number;
        tell_jot("Its notes and files stay.");
        show_jots();
      }
    });
    line.append(name, away);
    return line;
  }));
  renew("jot-removed", jots.removed.map((title, at) => {
    const line = document.createElement("li");
    const back = made("button", "Bring back", {class: "small", "data-at": "back" + at, "aria-label": "Bring back " + title});
    back.addEventListener("click", async () => { if (await save_jot()) do_jot("back " + title); });
    line.append(made("span", title), back);
    return line;
  }));
  part("jot-no-removed").hidden = jots.removed.length > 0;
  renew("jot-newest", jots.notes.slice(0, 5).map(one => jot_line(one, "new")));
  part("jot-no-newest").hidden = jots.notes.length > 0;
  jot_state();
}

part("jot-new").addEventListener("click", async () => {
  if (await save_jot() && await do_jot("new")) part("jot-title").select();
});
part("jot-save").addEventListener("click", save_jot);
part("jot-text").addEventListener("input", () => { sure_of_jot = ""; tell_jot(""); jot_state(); });
part("notes").addEventListener("keydown", event => {
  if (event.key.toLowerCase() !== "s" || !event.ctrlKey) return;
  event.preventDefault();
  save_jot();
});
part("jot-title").addEventListener("change", async () => {
  const words = part("jot-title").value.trim();
  if (jot === null || !words || words === jot.title) part("jot-title").value = jot === null ? "" : jot.title;
  else if (!await save_jot() || !await do_jot("rename " + jot.key + " " + words)) part("jot-title").value = jot.title;
});
part("jot-undo").addEventListener("click", () => do_jot("undo " + jot.key));
part("jot-remove").addEventListener("click", async () => {
  if (sure_of_jot === "note") do_jot("remove " + jot.key);
  else if (await save_jot()) {
    sure_of_jot = "note";
    tell_jot("You can bring it back afterwards.");
    jot_state();
  }
});
part("jot-every").addEventListener("click", () => { jot_only = 0; show_jots(); });
part("jot-collect").addEventListener("submit", async event => {
  event.preventDefault();
  const words = part("jot-collection").value.trim();
  if (words && await do_jot("collection " + words)) part("jot-collection").value = "";
});
let jot_typed = 0;
part("jot-find").addEventListener("input", async () => {
  const mine = jot_typed += 1;
  await pause(0.25);
  if (mine !== jot_typed) return;
  const words = part("jot-find").value.trim();
  const data = words ? await ask_jots("find " + words) : null;
  if (mine !== jot_typed) return;
  jot_found = words ? data === null ? [] : data.found || [] : null;
  show_jots();
});
const ask_before_leaving = event => event.preventDefault(); // only while something is not saved

// -- the user's projects: cards that connect a plan, programs and files; nothing here changes a file --

let cards_news = 0; // the last change that KYRON has told
let cards = {projects: [], present: 0, chosen: null, events: [], month: 0};
let cards_asked = 0; // counts the questions, so that a late answer changes nothing
let cards_shown = 0; // the question whose answer is on the page
let filter = "all";
let naming = 0; // the project that gets another name, or 0 for a new one
let sure_of = 0; // the project that is taken off the list with the next press
const KIND_ICONS = {Video: "run", Recording: "record", Code: "develop", Learning: "learn", Other: "projects"};

async function ask_projects(what) { // returns what to tell, or null if there was no answer
  const mine = cards_asked += 1;
  const data = await ask_home("projects " + what);
  if (data === null) return null;
  if (mine > cards_shown) { // a newer question that got no answer does not count
    cards_shown = mine;
    cards = data;
    show_cards();
  }
  return data.told;
}

async function do_project(what) {
  sure_of = 0;
  const told = await ask_projects(what);
  part("project-told").textContent = told === null ? "KYRON did not answer. Please try again." : told;
}

function made(kind, words, more = {}) {
  const one = document.createElement(kind);
  if (words) one.textContent = words;
  if (kind === "button") one.type = "button";
  for (const [name, value] of Object.entries(more)) one.setAttribute(name, value);
  return one;
}

function an_icon(name) {
  const icon = part("folder-icon").firstElementChild.cloneNode(true);
  icon.querySelector("use").setAttribute("href", "#i-" + (document.getElementById("i-" + name) ? name : "projects"));
  return icon;
}

function renew(name, lines) { // the keyboard stays where it was in this list
  const list = part(name);
  const held = list.contains(document.activeElement) ? document.activeElement.dataset.at : undefined;
  list.replaceChildren(...lines);
  list.hidden = !lines.length;
  if (held !== undefined) [...list.querySelectorAll("[data-at]")].find(one => one.dataset.at === held)?.focus({preventScroll: true});
}

const day_of = at => new Date(at * 1000).toLocaleString("en-GB", {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});

function show_cards() {
  const all = cards.projects;
  const count = state => all.filter(one => one.state === state).length;
  const told = (name, number, none = "None yet") => { part(name).textContent = number || none; };
  told("projects-total", all.length);
  told("projects-active", count("in progress"));
  told("projects-done", count("completed"));
  told("projects-month", cards.month);
  for (const [name, state] of [["projects-in-progress", "in progress"], ["projects-completed", "completed"], ["projects-planning", "planning"], ["projects-on-hold", "on hold"]]) told(name, count(state));
  part("projects-share").setAttribute("stroke-dasharray", (all.length ? Math.round(100 * count("completed") / all.length) : 0) + " 100");
  const sizes = all.map(one => one.size).filter(Boolean);
  const sum = what => sizes.reduce((so_far, one) => so_far + one[what], 0);
  const measured = all.length > 0 && sizes.length === all.length;
  const more = sizes.every(one => one.complete) ? "" : "more than ";
  for (const [name, what] of [["projects-size", "total"], ["size-code", "code"], ["size-videos", "videos"], ["size-images", "images"], ["size-other", "other"]]) {
    part(name).textContent = !measured ? "Not measured" : sum(what) ? more + size_of(sum(what)) : "None yet";
  }
  const shown = all.filter(one => filter === "all" || one.state === filter);
  part("projects-shown").textContent = filter === "all" ? "" : shown.length ? "Only: " + filter : "None is " + filter;
  renew("project-cards", shown.map(one => {
    const line = document.createElement("li");
    const way = made("button", "", {"aria-pressed": one.number === cards.present, "data-at": one.number, title: one.name});
    way.style.setProperty("--part", (one.steps ? Math.round(100 * one.done / one.steps) : one.state === "completed" ? 100 : 0) + "%");
    way.append(an_icon(KIND_ICONS[one.kind]), made("b", (one.star ? "\u2605 " : "") + one.name), made("small", one.steps ? one.done + " of " + one.steps + " steps" : one.state), document.createElement("i"));
    way.addEventListener("click", () => do_project("use " + one.number));
    line.append(way);
    return line;
  }));
  part("no-projects").hidden = all.length > 0;
  renew("project-stars", all.filter(one => one.star).map(one => {
    const line = document.createElement("li");
    const way = made("button", one.name, {"data-at": one.number, title: one.name});
    way.addEventListener("click", () => do_project("use " + one.number));
    line.append(way);
    return line;
  }));
  part("no-stars").hidden = all.some(one => one.star);
  renew("project-events", cards.events.map(one => {
    const line = made("li", one.text);
    line.append(made("small", one.project + ", " + day_of(one.at)));
    return line;
  }));
  part("no-events").hidden = cards.events.length > 0;
  show_chosen();
}

function show_chosen() { // the project on which the user works
  const chosen = cards.chosen;
  const one = cards.projects.find(card => card.number === cards.present);
  const known = Boolean(chosen && one);
  part("plan-of").textContent = known ? one.name : "";
  renew("project-plan", known ? chosen.steps.map((step, at) => {
    const line = made("li", "", {"data-state": step.state});
    const label = document.createElement("label");
    const box = made("input", "", {type: "checkbox", "data-at": "box" + at});
    box.checked = step.state === "done";
    box.addEventListener("change", () => do_project("step " + one.number + " " + (at + 1) + (box.checked ? " done" : " open")));
    label.append(box, step.what + (step.state === "skipped" ? " (left out)" : ""));
    line.append(label);
    if (PLACES.includes(step.where) && step.where !== "projects") {
      const way = made("button", step.where[0].toUpperCase() + step.where.slice(1), {"data-at": "go" + at, title: "Go to this workspace"});
      way.addEventListener("click", () => go(step.where));
      line.append(way);
    }
    return line;
  }) : []);
  part("no-plan").hidden = known && chosen.steps.length > 0;
  const told = (name, words, none = "None yet") => { part(name).textContent = part(name).title = words || none; };
  told("project-name", known && one.name);
  told("project-kind", known && one.kind);
  told("project-begun", known && day_of(chosen.made));
  told("project-size", known && one.size && one.size.total && (one.size.complete ? "" : "more than ") + size_of(one.size.total), known && one.size ? "None yet" : "Not measured");
  told("project-state", known && one.state[0].toUpperCase() + one.state.slice(1));
  told("project-steps", known && one.steps && one.done + " of " + one.steps + " done");
  const files = known ? chosen.files : [];
  told("assets-programs", known && chosen.programs.length);
  told("assets-videos", files.filter(file => file.kind === "Videos").length + (known ? chosen.recordings ?? 0 : 0));
  told("assets-images", files.filter(file => file.kind === "Images").length);
  told("assets-other", files.filter(file => !["Videos", "Images"].includes(file.kind)).length);
  part("show-assets").disabled = !known || !(files.length + chosen.programs.length);
  for (const way of part("project-ways").children) {
    way.disabled = !known || (["develop", "folder"].includes(way.dataset.do) && !chosen.places);
    const word = way.dataset.do;
    if (word === "done") way.textContent = known && one.state === "completed" ? "Open again" : "Finished";
    if (word === "hold") way.textContent = known && one.state === "on hold" ? "Go on" : "On hold";
    if (word === "star") way.textContent = known && one.star ? "No favourite" : "Favourite";
    if (word === "remove") way.textContent = known && sure_of === one.number ? "Press again" : "Remove from list";
  }
  renew("asset-list", known ? [...chosen.programs.map(program => {
    const line = document.createElement("li");
    line.append(made("span", program.name), made("small", program.there ? "Program" : "Program, not there now"));
    return line;
  }), ...files.map((file, at) => {
    const line = document.createElement("li");
    const out = made("button", "Take out", {"data-at": "out" + at, "aria-label": "Take out " + file.name});
    out.addEventListener("click", () => change_assets("unlink " + one.number + " " + at));
    line.append(made("span", file.name), made("small", file.key ? file.place : "Not there now"));
    if (file.key) {
      const way = made("button", "Open", {"data-at": "open" + at, "aria-label": "Open " + file.name});
      way.addEventListener("click", () => open_asset(file.key, false));
      line.append(way);
    }
    line.append(out);
    return line;
  })] : []);
}

let asked_asset = 0; // the file that waits for a yes to its program

function ask_asset(item, question) { // the question stands below the list, so that a renewed list does not take it away
  asked_asset = item;
  part("asset-yes").hidden = part("asset-no").hidden = !item;
  if (item) part("asset-told").textContent = question;
}

async function open_asset(item, agreed) {
  ask_asset(0);
  part("asset-back").hidden = true;
  part("asset-told").textContent = "Opening...";
  const data = await ask_galaxy("open-item", {item: item + (agreed ? " yes" : "")});
  if (data === null) part("asset-told").textContent = "This is not possible now.";
  else if (data.ask) {
    ask_asset(item, "Open it with " + data.ask + "?");
    part("asset-yes").focus();
  } else part("asset-told").textContent = data.told;
}

async function change_assets(what) { // take a file out, or put it back
  ask_asset(0);
  const told = await ask_projects(what);
  part("asset-told").textContent = told === null ? "KYRON did not answer. Please try again." : told;
  part("asset-back").hidden = !cards.out;
}
part("asset-yes").addEventListener("click", () => open_asset(asked_asset, true));
part("asset-no").addEventListener("click", () => { ask_asset(0); part("asset-told").textContent = "Not opened."; });
part("asset-back").addEventListener("click", () => change_assets("back " + cards.present));

function show_assets() {
  ask_asset(0);
  part("asset-told").textContent = "";
  part("asset-back").hidden = true;
  if (!part("project-assets").open) part("project-assets").showModal();
}

part("about-project").addEventListener("click", async () => { // from the galaxy into the present project
  const told = await ask_projects("link " + cards.present + " " + about_item.key);
  part("folder-hint").textContent = told === null ? "KYRON did not answer. Please try again." : told;
  close_about();
});

function name_project(number, words) {
  naming = number;
  part("h-name-project").textContent = number ? "Another name" : "New project";
  part("project-words").value = words;
  part("name-project").showModal();
  part("project-words").select();
}

part("project-ways").addEventListener("click", event => {
  const word = event.target.dataset.do;
  const one = cards.projects.find(card => card.number === cards.present);
  if (!word || !one) return;
  if (word === "rename") name_project(one.number, one.name);
  else if (word === "remove" && sure_of !== one.number) {
    sure_of = one.number;
    show_chosen();
    part("project-told").textContent = "Its plan and history go. Your files and programs stay.";
  } else do_project({done: one.state === "completed" ? "active" : "done", hold: one.state === "on hold" ? "active" : "hold", star: one.star ? "unstar" : "star", develop: "develop", folder: "folder", remove: "remove"}[word] + " " + one.number);
});
part("project-filters").addEventListener("click", event => {
  const way = event.target.closest("button");
  if (!way) return;
  filter = way.dataset.filter;
  for (const other of part("project-filters").querySelectorAll("button")) other.setAttribute("aria-pressed", other === way);
  show_cards();
});
part("begin-project").addEventListener("click", () => name_project(0, ""));
part("plan-project").addEventListener("click", () => {
  talk(true);
  part("text").value = "Make a plan: ";
  part("text").focus();
});
part("file-project").addEventListener("click", () => {
  show_tab("galaxy", TABS);
  go("learn");
});
part("project-form").addEventListener("submit", event => {
  event.preventDefault();
  const words = part("project-words").value.replace(/\s+/g, " ").trim();
  if (!words) return;
  part("name-project").close();
  do_project(naming ? "rename " + naming + " " + words : "new " + words);
});
part("show-assets").addEventListener("click", show_assets);
part("close-name-project").addEventListener("click", () => part("name-project").close());
part("close-project-assets").addEventListener("click", () => part("project-assets").close());

let texts_sent = 0; // messages of this page
let go_seen = 0; // where EREN has gone last

function go_along(where) { // EREN goes to another workspace, and the conversation comes along
  const [name, tab, one] = where.split("/");
  if (name === "missions") {
    open_missions(true);
    return;
  }
  docked = true;
  if (TABS.includes(tab)) show_tab(tab, TABS);
  go(name);
  if (tab === "notes" && one) open_jot(Number(one));
  if (name === "develop" && tab && file_now !== Number(tab)) open_file(Number(tab));
  if (tab === "files") {
    show_assets();
    return;
  }
  if (name === "home") talk(true);
  part("talk").scrollTop = part("talk").scrollHeight;
  part("text").focus();
}

async function ask_home(what) { // returns the data, or null: nothing depends on it
  const mine = session;
  if (key === null) return null;
  try {
    const reply = await ask("home", {do: what});
    return mine === session && reply.status === 200 ? reply.data : null;
  } catch {
    return null;
  }
}

async function greet() { // the first page of a run gets EREN's briefing
  tell_where();
  const data = await ask_home("hello");
  if (data === null || !data.request) return;
  if (place === "home") talk(true);
  const say_it = () => {
    if (texts_sent) return; // it is answered already
    own.add(data.request);
    say_aloud(data.request);
  };
  if (navigator.userActivation.hasBeenActive) say_it();
  else document.addEventListener("click", () => setTimeout(say_it), {once: true}); // Brave allows no sound before; a click on Yes comes first
}

let where_told = "";
let telling_where = false;

async function tell_where() { // what "this" and "here" mean: only fixed words and KYRON's own numbers, no name; one after the other
  const now = () => JSON.stringify({place, tab: TABS.find(one => !part(one).hidden), folder: place === "learn" && folder.length ? folder_way.at(-1) : "",
    item: place === "learn" && !part("notes").hidden ? jot ? jot.key : 0 : place === "learn" && folder.length ? (about_item ? about_item.key : touched_item) : 0});
  if (telling_where) return;
  telling_where = true;
  try {
    while (key !== null && !document.hidden && now() !== where_told) {
      where_told = now();
      await ask_home("at " + where_told);
    }
  } finally {
    telling_where = false;
  }
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) { where_told = ""; tell_where(); } }); // the page in front counts

let place_told = "";
let telling_place = false;

async function tell_place() { // in Develop "open photo list" means a program there; one message after the other, so that the last one counts
  const now = () => place === "develop" ? "develop" : "other";
  if (telling_place) return;
  telling_place = true;
  try {
    while (key !== null && now() !== place_told && (now() === "develop" || place_told)) {
      place_told = now();
      await ask_code("place " + place_told);
    }
  } finally {
    telling_place = false;
  }
}

let tabs_told = "";
let telling_tabs = false;

async function tell_tabs() { // which files are open, and which of them hold something that is not saved; also one after the other
  const now = () => [...files_open].map(([number, one]) => number + (one.dirty ? "*" : "")).join(" ");
  if (telling_tabs || key === null) return;
  telling_tabs = true;
  try {
    while (now() !== tabs_told && key !== null) {
      tabs_told = now();
      await ask_code("tabs " + tabs_told);
    }
  } finally {
    telling_tabs = false;
  }
}

let touched_seen = null; // the last change that EREN has made to files, as a number

async function renew_files({number, keys}, live) { // open tabs show what EREN has changed; what is typed and not saved stays
  if (touched_seen === number) return;
  const first = touched_seen === null;
  touched_seen = number;
  if (!live && first) return;
  for (const one of keys) {
    const open = files_open.get(one);
    if (!open || open.dirty) continue;
    const data = await ask_code("look " + one);
    if (files_open.get(one) !== open || open.dirty) continue;
    if (data.problem) { // it is not there any more
      close_file(one, true);
      continue;
    }
    open.mark = data.mark;
    to_editor({do: "renew", key: one, text: data.text});
  }
  if (projects.length) show_tree();
  const state = await ask_code("show");
  if (!state.problem) show_projects(state);
}

function choose_file(number) {
  file_now = number;
  code_note("");
  if (number !== null) {
    to_editor({do: "show", key: number});
    now_in_front(number);
  }
  show_files();
}

function label_of(one) { // every program of EREN is a main.py in a folder with its name
  return /.\\main\.py$/i.test(one.way) ? one.way.slice(0, -8) : one.name;
}

function show_files() { // the tabs over the text, and what depends on the present file
  part("open-files").replaceChildren(...[...files_open].map(([number, one]) => {
    const line = document.createElement("li"), shut = document.createElement("button"), name = document.createElement("button"), words = document.createElement("span");
    name.type = shut.type = "button";
    words.textContent = label_of(one);
    name.title = one.way + (one.dirty ? " (not saved)" : "");
    name.append(words);
    name.addEventListener("click", () => choose_file(number));
    shut.className = "shut";
    shut.setAttribute("aria-label", "Close " + one.name);
    shut.append(icon_of("close"));
    shut.addEventListener("click", () => close_file(number, false));
    if (number === file_now) line.dataset.now = "";
    if (one.dirty) line.dataset.unsaved = "";
    line.append(name, shut);
    return line;
  }));
  part("code-frame").hidden = file_now === null;
  part("no-file").hidden = file_now !== null;
  tell_tabs();
  mark_file();
  code_ways();
}

const ask_first = event => event.preventDefault(); // Ctrl+W and a new load belong to Brave; it asks the user

function code_ways() {
  // only while something is unsaved: merely listening makes every new load slower
  if ([...files_open.values()].some(one => one.dirty)) addEventListener("beforeunload", ask_first);
  else removeEventListener("beforeunload", ask_first);
  const now = files_open.get(file_now);
  part("code-place").textContent = now ? now.way + ", line " + line_now + (now.dirty ? ", not saved" : "") : "";
  part("save-file").disabled = !now || !now.dirty;
  part("in-vscode").disabled = !projects.length;
  part("run-file").disabled = !was_running && !(now && /\.pyw?$/i.test(now.name));
  part("run-tests").disabled = was_running || !projects.length;
  part("check-code").disabled = was_running || !projects.length;
}

function close_file(number, sure) {
  const one = files_open.get(number);
  if (one.dirty && !sure) {
    choose_file(number);
    code_note(one.name + " is not saved.", "Close it without saving", () => close_file(number, true));
    return;
  }
  files_open.delete(number);
  to_editor({do: "close", key: number});
  if (number === file_now) choose_file(files_open.size ? [...files_open.keys()].pop() : null);
  else show_files();
}

function save_file(number) {
  const one = files_open.get(number);
  if (!one || one.fixed) return;
  one.again = one.saving; // typed and saved once more while KYRON is still writing
  if (one.saving || !one.dirty) return;
  one.saving = true;
  to_editor({do: "text", key: number});
}

async function write_file(number, text, version) {
  const one = files_open.get(number);
  if (!one || !one.saving) return; // nobody asked for it
  const data = await ask_code("save " + number + " " + one.mark + "\n" + text);
  one.saving = false;
  if (data.problem) {
    if (files_open.get(number) !== one) return;
    choose_file(number);
    code_note(data.problem, data.problem.startsWith("This file was changed") ? "Load it again and lose my text" : "", () => {
      one.dirty = false;
      open_file(number);
    });
    if (!data.problem.startsWith("This file was changed")) part("note-act").hidden = true;
    return;
  }
  one.mark = data.mark;
  to_editor({do: "saved", key: number, version});
  if (number === file_now) code_note("");
  ask_results(false);
  if (one.again) {
    one.again = false;
    one.saving = true;
    to_editor({do: "text", key: number});
  }
}

addEventListener("message", event => { // only from the editor's frame; what it says is text and never becomes code
  const frame = part("code-frame").contentWindow, said = event.data;
  if (!frame || event.source !== frame || typeof said !== "object" || said === null) return;
  const one = files_open.get(said.key);
  if (said.is === "ready") {
    frame_ready = true;
    for (const content of frame_waits.splice(0)) to_editor(content);
  } else if (said.is === "broken") code_note("The editor could not be loaded. Please load the page again.");
  else if (said.is === "save") save_file(file_now);
  else if (said.is === "talk") talk(!document.body.classList.contains("open"));
  else if (said.is === "way" && Number.isInteger(said.number)) send_way(said.number);
  else if (said.is === "text" && one && typeof said.text === "string") write_file(said.key, said.text, said.version);
  else if (said.is === "changed" && one) {
    one.dirty = said.dirty === true;
    show_files();
    const {then} = one;
    delete one.then;
    if (then && !one.dirty) then(); // only the editor knows that everything typed is saved
  } else if (said.is === "opened") {
    if (said.key === file_now) keyboard_to_editor();
  } else if (said.is === "place" && said.key === file_now && Number.isInteger(said.line)) {
    line_now = said.line;
    code_ways();
  }
});
addEventListener("keydown", event => {
  if (place !== "develop" || !event.ctrlKey || event.altKey || event.shiftKey || event.key.toLowerCase() !== "s") return;
  event.preventDefault();
  save_file(file_now);
});
part("save-file").addEventListener("click", () => save_file(file_now));
part("note-act").addEventListener("click", () => {
  const act = note_act;
  code_note("");
  if (act) act();
});
part("note-no").addEventListener("click", () => code_note(""));
part("in-vscode").addEventListener("click", async () => {
  const now = files_open.get(file_now);
  if (now && now.dirty) {
    code_note("Please save first, so that Visual Studio Code shows the same text.");
    return;
  }
  const data = await ask_code("vscode " + (now ? file_now + " " + line_now : projects[0].key + " 0"));
  code_note(data.problem || "");
});
part("run-file").addEventListener("click", () => was_running ? ask_code("stop") : start_code("run", file_now));
part("run-tests").addEventListener("click", () => start_code("test", projects[0].key));
part("check-code").addEventListener("click", async () => code_note((await ask_code("check " + projects[0].key)).problem || ""));
part("close-output").addEventListener("click", () => {
  part("code-output").hidden = true;
});
part("wide").addEventListener("click", () => {
  part("wide").setAttribute("aria-pressed", document.body.classList.toggle("wide"));
});
for (const button of part("side-tabs").children) button.addEventListener("click", () => {
  part("bench").dataset.side = button.dataset.side;
  for (const other of part("side-tabs").children) other.setAttribute("aria-pressed", other === button);
});
part("choose-project").addEventListener("click", () => {
  part("projects-problem").textContent = "";
  part("projects").showModal();
  if (key === null) part("projects-problem").textContent = "Not signed in. Press Enter in KYRON's window for a new link.";
});
part("close-projects").addEventListener("click", () => part("projects").close());
for (const [form, field, word] of [["new-project", "new-name", "new "], ["add-project", "add-folder", "add "]]) part(form).addEventListener("submit", async event => {
  event.preventDefault();
  const words = part(field).value.trim();
  if (!words || !show_projects(await ask_code(word + words))) return;
  part(field).value = "";
  part("projects").close();
});
part("new-file").addEventListener("click", () => {
  part("file-problem").textContent = "";
  part("file-where").textContent = "Its name, in the folder " + folder_name;
  part("name-file").showModal();
});
part("close-name-file").addEventListener("click", () => part("name-file").close());
part("file-form").addEventListener("submit", async event => {
  event.preventDefault();
  const words = part("file-name").value.trim(), where = folder_now;
  if (!words) return;
  const data = await ask_code("file " + where + " " + words);
  part("file-problem").textContent = data.problem || "";
  if (data.problem) return;
  part("file-name").value = "";
  part("name-file").close();
  const list = document.querySelector(`#tree [data-folder="${where}"]`);
  await fill_folder(list || part("tree"), list ? where : projects[0].key);
  open_file(data.key);
});

function arrive() { // at the start, with a new link in the same tab, or with "back"
  const code = location.hash.length > 1 && !location.hash.startsWith("#/");
  part("apps").close();
  part("alerts").close();
  part("projects").close();
  part("name-file").close();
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
