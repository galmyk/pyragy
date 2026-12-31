"use strict";

const PYODIDE_VERSION = "314.0.8";
const PYODIDE_BASE = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

const PYTHON_HELPERS = String.raw`
import json
import pyragy

_SCRIPT_NAMES = {
    "latn": "Latin",
    "cyrl": "Cyrillic",
    "arab": "Perso-Arabic",
    "unknown": "Unknown",
}

def pyragy_convert(raw):
    data = json.loads(raw)
    text = data.get("text", "")
    source = data.get("source") or None
    target = data.get("target", "latn")
    detected = pyragy.detect_script(text)
    result = {
        "detected": detected,
        "detectedName": _SCRIPT_NAMES.get(detected, detected),
        "fold": pyragy.fold(text) if text else "",
        "output": "",
    }
    try:
        result["output"] = pyragy.convert(text, source=source, target=target)
        result["ok"] = True
    except Exception as exc:
        result["ok"] = False
        result["error"] = str(exc)
    return json.dumps(result)

def pyragy_search(raw):
    data = json.loads(raw)
    query = data.get("query", "")
    candidates = []
    seen = set()
    for item in data.get("candidates", []):
        value = item.strip()
        if value and value not in seen:
            seen.add(value)
            candidates.append(value)
    if not candidates:
        return json.dumps({
            "ok": True,
            "matches": [],
            "total": 0,
            "queryFold": pyragy.fold(query),
        })
    try:
        matches = pyragy.search(query, candidates, limit=8)
        return json.dumps({
            "ok": True,
            "total": len(candidates),
            "queryFold": pyragy.fold(query),
            "matches": [
                {
                    "candidate": match.candidate,
                    "score": match.score,
                    "distance": match.distance,
                    "fold": pyragy.fold(match.candidate),
                }
                for match in matches
            ],
        })
    except Exception as exc:
        return json.dumps({
            "ok": False,
            "error": str(exc),
            "matches": [],
            "total": len(candidates),
            "queryFold": pyragy.fold(query),
        })
`;

const els = {
  runtime: document.getElementById("runtime"),
  runtimeText: document.getElementById("runtime-text"),
  runtimeDetail: document.getElementById("runtime-detail"),
  demoGrid: document.getElementById("demo-grid"),
  input: document.getElementById("convert-input"),
  source: document.getElementById("source-select"),
  output: document.getElementById("convert-output"),
  detected: document.getElementById("detected-label"),
  fold: document.getElementById("fold-label"),
  copy: document.getElementById("copy-button"),
  query: document.getElementById("search-query"),
  candidates: document.getElementById("search-candidates"),
  summary: document.getElementById("search-summary"),
  results: document.getElementById("search-results"),
};

let api = null;
let ready = false;
let convertSeq = 0;
let searchSeq = 0;

function debounce(fn, delay) {
  let timer = null;
  return (...args) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => fn(...args), delay);
  };
}

function setRuntime(state, text, detail = "") {
  els.runtime.dataset.state = state;
  els.runtimeText.textContent = text;
  els.runtimeDetail.textContent = detail;
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Failed to load ${src}`));
    document.head.appendChild(script);
  });
}

async function findWheel() {
  try {
    const response = await fetch("wheel.json", { cache: "no-store" });
    if (!response.ok) {
      return null;
    }
    const data = await response.json();
    if (data && typeof data.wheel === "string") {
      return new URL(data.wheel, document.baseURI).href;
    }
  } catch (_error) {
    // No staged wheel manifest (e.g. running from source without a build).
  }
  return null;
}

function callPython(name, payload) {
  const raw = api[name](JSON.stringify(payload));
  return JSON.parse(raw);
}

function currentTarget() {
  const checked = document.querySelector(
    'input[name="target"]:checked'
  );
  return checked ? checked.value : "latn";
}

function runConvert() {
  if (!ready) {
    return;
  }
  const seq = ++convertSeq;
  const target = currentTarget();
  const payload = {
    text: els.input.value,
    source: els.source.value || null,
    target,
  };

  try {
    const result = callPython("pyragy_convert", payload);
    if (seq !== convertSeq) {
      return;
    }
    els.output.classList.toggle("is-error", !result.ok);
    els.output.textContent = result.ok
      ? result.output
      : result.error || "Conversion failed";
    els.output.dir = target === "arab" ? "rtl" : "ltr";
    els.detected.textContent = result.detectedName
      ? `${result.detectedName} (${result.detected})`
      : "—";
    els.fold.textContent = result.fold || "(empty)";
    els.copy.disabled = !result.ok || !result.output;
  } catch (error) {
    if (seq !== convertSeq) {
      return;
    }
    els.output.classList.add("is-error");
    els.output.textContent = String(error);
    els.copy.disabled = true;
  }
}

function makeEmpty(message) {
  const item = document.createElement("li");
  item.className = "results-empty";
  item.textContent = message;
  return item;
}

function renderResults(result) {
  const fragment = document.createDocumentFragment();

  for (const [index, match] of result.matches.entries()) {
    const item = document.createElement("li");
    item.className = "result";

    const main = document.createElement("div");
    main.className = "result-main";

    const rank = document.createElement("span");
    rank.className = "result-rank";
    rank.textContent = String(index + 1).padStart(2, "0");

    const word = document.createElement("span");
    word.className = "result-word";
    word.dir = "auto";
    word.textContent = match.candidate;

    main.append(rank, word);

    const stats = document.createElement("div");
    stats.className = "result-stats";

    const score = document.createElement("span");
    score.className = "result-score";
    score.textContent = `${Math.round(match.score * 100)}%`;

    const distance = document.createElement("span");
    distance.textContent = `d=${match.distance}`;

    stats.append(score, distance);

    const fold = document.createElement("div");
    fold.className = "result-fold";
    fold.textContent = `fold: ${match.fold}`;

    const bar = document.createElement("div");
    bar.className = "result-bar";
    const fill = document.createElement("span");
    fill.style.width = `${Math.max(0, Math.min(100, Math.round(match.score * 100)))}%`;
    bar.append(fill);

    item.append(main, stats, fold, bar);
    fragment.append(item);
  }

  els.results.replaceChildren(fragment);
}

function runSearch() {
  if (!ready) {
    return;
  }
  const seq = ++searchSeq;
  const query = els.query.value.trim();

  if (!query) {
    els.summary.textContent = "Type a query to search across scripts.";
    els.results.replaceChildren(makeEmpty("Type a query above."));
    return;
  }

  const candidates = els.candidates.value
    .split(/[\n,]+/)
    .map((value) => value.trim())
    .filter(Boolean);

  if (candidates.length === 0) {
    els.summary.textContent = "No candidates yet.";
    els.results.replaceChildren(
      makeEmpty("Add at least one word or phrase to the candidates box.")
    );
    return;
  }

  try {
    const result = callPython("pyragy_search", { query, candidates });
    if (seq !== searchSeq) {
      return;
    }

    if (!result.ok) {
      els.summary.textContent = "Search failed.";
      els.results.replaceChildren(
        makeEmpty(result.error || "Search failed.")
      );
      return;
    }

    els.summary.textContent =
      `fold("${query}") → "${result.queryFold}" · ` +
      `${result.matches.length} of ${result.total} candidates`;

    if (result.matches.length === 0) {
      els.results.replaceChildren(
        makeEmpty("No matches in this corpus.")
      );
    } else {
      renderResults(result);
    }
  } catch (error) {
    if (seq !== searchSeq) {
      return;
    }
    els.summary.textContent = "Search failed.";
    els.results.replaceChildren(makeEmpty(String(error)));
  }
}

function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text);
  }
  return new Promise((resolve, reject) => {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try {
      if (document.execCommand("copy")) {
        resolve();
      } else {
        reject(new Error("Copy command was rejected"));
      }
    } catch (error) {
      reject(error);
    } finally {
      area.remove();
    }
  });
}

function flashCopy(label) {
  window.clearTimeout(flashCopy.timer);
  els.copy.textContent = label;
  flashCopy.timer = window.setTimeout(() => {
    els.copy.textContent = "Copy";
  }, 1400);
}

async function boot() {
  setRuntime(
    "loading",
    "Downloading Python runtime…",
    "about 10 MB, cached after the first visit"
  );

  await loadScript(`${PYODIDE_BASE}pyodide.js`);
  const pyodide = await loadPyodide({ indexURL: PYODIDE_BASE });

  setRuntime("loading", "Installing pyragy…", "");
  await pyodide.loadPackage("micropip");

  const wheelUrl = await findWheel();
  const installTarget = wheelUrl || "pyragy";
  await pyodide.runPythonAsync(
    `import micropip\nawait micropip.install(${JSON.stringify(installTarget)})`
  );

  await pyodide.runPythonAsync(PYTHON_HELPERS);

  api = {
    pyragy_convert: pyodide.globals.get("pyragy_convert"),
    pyragy_search: pyodide.globals.get("pyragy_search"),
  };

  const libraryVersion = pyodide.runPython("pyragy.__version__");
  const pythonVersion = pyodide.runPython(
    "'.'.join(map(str, __import__('sys').version_info[:3]))"
  );

  ready = true;
  els.demoGrid.setAttribute("aria-busy", "false");
  setRuntime(
    "ready",
    `Python ${pythonVersion} · pyragy ${libraryVersion} ready`,
    "running locally in your browser"
  );

  runConvert();
  runSearch();
}

function showBootError(error) {
  ready = false;
  els.demoGrid.setAttribute("aria-busy", "false");
  const message = error && error.message ? error.message : String(error);
  setRuntime("error", "Live demo couldn't start", message);
  els.output.classList.add("is-error");
  els.output.textContent =
    "The Python runtime failed to load. Check your connection and reload, " +
    "or install pyragy locally with: pip install pyragy";
  els.copy.disabled = true;
  els.summary.textContent = "Unavailable while the runtime is offline.";
  els.results.replaceChildren(
    makeEmpty("The live search needs the Python runtime.")
  );
}

function init() {
  els.copy.disabled = true;
  els.results.replaceChildren(makeEmpty("Starting the Python runtime…"));

  const onConvertInput = debounce(runConvert, 120);
  const onSearchInput = debounce(runSearch, 160);

  els.input.addEventListener("input", onConvertInput);
  els.source.addEventListener("change", runConvert);
  document.querySelectorAll('input[name="target"]').forEach((radio) => {
    radio.addEventListener("change", runConvert);
  });

  document.querySelectorAll("[data-example]").forEach((button) => {
    button.addEventListener("click", () => {
      els.input.value = button.dataset.example || "";
      runConvert();
    });
  });

  els.copy.addEventListener("click", async () => {
    const text = els.output.textContent || "";
    if (!text) {
      return;
    }
    try {
      await copyText(text);
      flashCopy("Copied!");
    } catch (_error) {
      flashCopy("Press ⌘C");
    }
  });

  els.query.addEventListener("input", onSearchInput);
  els.candidates.addEventListener("input", onSearchInput);
  document.querySelectorAll("[data-query]").forEach((button) => {
    button.addEventListener("click", () => {
      els.query.value = button.dataset.query || "";
      runSearch();
    });
  });

  boot().catch(showBootError);
}

init();
