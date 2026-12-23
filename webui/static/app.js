// The temporary page of M2: sign in, send a message, show the answers.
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

const part = name => document.getElementById(name);
const pause = seconds => new Promise(done => setTimeout(done, seconds * 1000));

let key = null;
let session = 0; // grows with every sign-in, so that whatever belongs to an earlier one ends
let shown = 0; // the number of the last event on the page
let run = null; // the key of the run whose conversation is on the page
let sending = false;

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
  part("core").textContent = "Core: " + name;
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
  const code = location.hash.slice(1);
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
      show(reply.data);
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

function show(updates) {
  core(CORE[updates.state] || "Unknown");
  const model = updates.model;
  part("model").textContent = "AI model: " + (MODEL[model.state] || MODEL.unavailable)
    + (model.problem ? " (" + model.problem + ")" : "");
  if (updates.missed) say("Older messages are no longer shown.");
  const page = document.querySelector("main");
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
    part("talk").append(line);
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
addEventListener("hashchange", () => {
  if (location.hash.length > 1) begin(); // a new link in the same tab does not load the page again
});
begin();
}
