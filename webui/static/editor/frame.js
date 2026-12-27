// The code editor in its locked frame. It knows no key and no path and can ask no server; it only exchanges texts with KYRON's page.
"use strict";

{
const HERE = new URL(".", document.currentScript.src).href;
const WORKER = HERE + "vs/assets/editor.worker-Dpo8bqBT.js";
const LANGUAGES = {py: "python", pyw: "python", js: "javascript", mjs: "javascript", ts: "typescript", html: "html", htm: "html", css: "css", json: "json", md: "markdown",
  ps1: "powershell", bat: "bat", cmd: "bat", xml: "xml", svg: "xml", yml: "yaml", yaml: "yaml", toml: "ini", ini: "ini", cfg: "ini", c: "c", h: "cpp", cpp: "cpp", hpp: "cpp",
  cs: "csharp", java: "java", rs: "rust", go: "go", lua: "lua", sql: "sql", sh: "shell", php: "php", rb: "ruby", kt: "kotlin", swift: "swift"};
const tell = content => parent.postMessage(content, "*"); // the frame has no origin, so it cannot name one; there is nothing secret in it

self.MonacoEnvironment = {getWorker: () => new Worker(URL.createObjectURL(new Blob([`importScripts(${JSON.stringify(WORKER)})`], {type: "text/javascript"})))};
require.config({paths: {vs: HERE + "vs"}});
require(["vs/editor/editor.main"], () => {
  // only the colours of these languages: their checkers are large, and without the whole project they would find wrong mistakes
  const none = Object.fromEntries(["completionItems", "hovers", "documentSymbols", "definitions", "references", "documentHighlights", "rename", "diagnostics", "documentRangeFormattingEdits",
    "documentFormattingEdits", "signatureHelp", "onTypeFormattingEdits", "codeActions", "inlayHints", "colors", "foldingRanges", "selectionRanges", "links", "tokens"].map(one => [one, false]));
  const {typescript, json, css, html} = {...monaco.languages, ...monaco};
  for (const one of [typescript?.typescriptDefaults, typescript?.javascriptDefaults, css?.cssDefaults, css?.scssDefaults, css?.lessDefaults, html?.htmlDefaults]) one?.setModeConfiguration(none);
  json?.jsonDefaults.setModeConfiguration({...none, tokens: true}); // its colours come from there
  monaco.editor.defineTheme("kyron", {base: "vs-dark", inherit: true, rules: [], colors: {
    "editor.background": "#060818", "editorGutter.background": "#070A1C", "editor.lineHighlightBackground": "#0E1230", "minimap.background": "#070A1C", "editorCursor.foreground": "#B08CFF",
    "editor.selectionBackground": "#3B2E85", "editorLineNumber.foreground": "#4F5A85", "editorLineNumber.activeForeground": "#A98BFF"}});
  const look = {theme: "kyron", automaticLayout: true, fontFamily: '"Cascadia Code", Consolas, "Nirmala UI", monospace', fontSize: 14, unicodeHighlight: {ambiguousCharacters: false, nonBasicASCII: false}};
  const editor = monaco.editor.create(document.getElementById("code"), {...look, model: null, tabSize: 4, scrollBeyondLastLine: false});
  const files = new Map(); // number: {model, saved, view, fixed, dirty}
  let now = null;

  const show = key => {
    const file = files.get(key);
    if (now !== null && files.has(now)) files.get(now).view = editor.saveViewState();
    now = file ? key : null;
    editor.setModel(file ? file.model : null);
    if (!file) return;
    editor.updateOptions({readOnly: file.fixed});
    if (file.view) editor.restoreViewState(file.view);
    where();
  };
  const where = () => {
    const at = editor.getPosition();
    if (now !== null && at) tell({is: "place", key: now, line: at.lineNumber, column: at.column});
  };
  const look_at = (key, file) => { // changed or not; undoing everything makes it unchanged again
    const dirty = file.model.getAlternativeVersionId() !== file.saved;
    if (dirty === file.dirty) return;
    file.dirty = dirty;
    tell({is: "changed", key, dirty});
  };
  const DO = {
    open({key, name, text, fixed, line}) {
      const old = files.get(key);
      if (old) old.model.dispose();
      const model = monaco.editor.createModel(text, LANGUAGES[name.toLowerCase().split(".").pop()] || "plaintext");
      const file = {model, saved: model.getAlternativeVersionId(), view: null, fixed: !!fixed, dirty: false};
      files.set(key, file);
      model.onDidChangeContent(() => look_at(key, file));
      if (now === key) now = null;
      show(key);
      if (line) {
        editor.setPosition({lineNumber: line, column: 1});
        editor.revealLineInCenter(line);
      }
      if (old && old.dirty) tell({is: "changed", key, dirty: false});
      tell({is: "opened", key});
    },
    renew({key, text}) { // EREN has changed the file; the place stays, and "undo" in the editor still knows the text before
      const file = files.get(key);
      if (!file || file.dirty || file.model.getValue() === text) return;
      const view = now === key ? editor.saveViewState() : file.view;
      file.saved = NaN; // so that the change itself is not taken for something typed
      file.model.setEOL(text.includes("\r\n") ? monaco.editor.EndOfLineSequence.CRLF : monaco.editor.EndOfLineSequence.LF);
      file.model.pushEditOperations([], [{range: file.model.getFullModelRange(), text}], () => null);
      file.saved = file.model.getAlternativeVersionId();
      file.dirty = true;
      look_at(key, file);
      if (now === key && view) editor.restoreViewState(view);
    },
    go({key, line}) {
      const file = files.get(key);
      if (!file) return;
      if (now !== key) show(key);
      editor.setPosition({lineNumber: Math.min(Math.max(line, 1), file.model.getLineCount()), column: 1});
      editor.revealLineInCenter(editor.getPosition().lineNumber);
      tell({is: "opened", key});
    },
    show({key}) {
      show(key);
      tell({is: "opened", key});
    },
    close({key}) {
      const file = files.get(key);
      if (!file) return;
      if (now === key) show(null);
      files.delete(key);
      file.model.dispose();
    },
    text({key}) {
      const file = files.get(key);
      if (file) tell({is: "text", key, text: file.model.getValue(), version: file.model.getAlternativeVersionId()});
    },
    saved({key, version}) { // what was typed while KYRON saved is still unsaved
      const file = files.get(key);
      if (!file) return;
      file.saved = version;
      look_at(key, file);
    },
    focus() { editor.focus(); },
  };
  addEventListener("message", event => {
    if (event.source === parent && Object.hasOwn(DO, event.data?.do)) DO[event.data.do](event.data);
  });
  editor.onDidChangeCursorPosition(where);
  addEventListener("keydown", event => { // before the editor sees them
    if (event.altKey && !event.ctrlKey && !event.shiftKey && !event.metaKey && /^Digit[1-9]$/.test(event.code)) {
      event.preventDefault();
      event.stopImmediatePropagation();
      if (!event.repeat) tell({is: "way", number: Number(event.code[5])});
      return;
    }
    if (!event.ctrlKey || event.altKey || event.shiftKey || event.metaKey) return;
    const wish = {s: "save", k: "talk"}[event.key.toLowerCase()];
    if (!wish) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!event.repeat) tell({is: wish});
  }, true);
  tell({is: "ready"});
}, () => tell({is: "broken"}));
}
