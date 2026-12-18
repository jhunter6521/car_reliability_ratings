"use strict";

// State lives in the URL hash (#year=2019&makes=Honda) so a view can be bookmarked or shared.
const state = { years: [], makes: [], year: null, selectedMakes: new Set(), search: "",
                showUnscored: true, sortKey: "make", sortDir: 1, data: null };
const $ = (sel) => document.querySelector(sel);

async function getJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
  return res.json();
}

// Build DOM nodes with textContent only (data is never inserted as HTML).
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k === "dataset") Object.assign(node.dataset, v);
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) if (c !== null && c !== undefined) node.append(c);
  return node;
}

function scoreClass(q) {
  if (q === null || q === undefined) return "";
  if (q >= 91) return "s7";
  if (q >= 86) return "s6";
  if (q >= 81) return "s5";
  if (q >= 76) return "s4";
  if (q >= 70) return "s3";
  if (q >= 65) return "s2";
  return "s1";
}

const dash = "–";
const fmt = (v) => (v === null || v === undefined ? dash : String(v));
const genYears = (r) => `${r.first_model_year}${dash}${r.last_model_year ?? "now"}`;
const labelText = (r) => r.label || (r.status === "not_found" ? "No score found" : r.status ? "" : "No data");

function sourceLink(url) {
  return url ? el("a", { href: url, target: "_blank", rel: "noopener" }, "J.D. Power") : dash;
}

// ------------------------------------------------------------------ URL state
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const y = Number(p.get("year"));
  state.year = state.years.includes(y) ? y : state.years[0];
  const m = (p.get("makes") || "").split(",").filter((x) => state.makes.includes(x));
  state.selectedMakes = new Set(m.length ? m : state.makes);
}

function writeHash() {
  const p = new URLSearchParams({ year: state.year });
  if (state.selectedMakes.size !== state.makes.length) p.set("makes", [...state.selectedMakes].join(","));
  history.replaceState(null, "", "#" + p.toString());
}

// ------------------------------------------------------------------ controls
function buildControls() {
  const sel = $("#year");
  sel.replaceChildren(...state.years.map((y) => el("option", { value: y }, String(y))));
  sel.addEventListener("change", () => setYear(Number(sel.value)));
  // years are sorted newest first: "previous" = older
  $("#prev").addEventListener("click", () => step(1));
  $("#next").addEventListener("click", () => step(-1));

  const box = $("#makes");
  for (const make of state.makes) {
    const cb = el("input", { type: "checkbox", value: make });
    cb.addEventListener("change", () => {
      cb.checked ? state.selectedMakes.add(make) : state.selectedMakes.delete(make);
      writeHash();
      render();
    });
    box.append(el("label", {}, cb, make));
  }
  $("#search").addEventListener("input", (e) => { state.search = e.target.value.trim().toLowerCase(); render(); });
  $("#show-unscored").addEventListener("change", (e) => { state.showUnscored = e.target.checked; render(); });

  for (const th of document.querySelectorAll("#ratings th[data-key]")) {
    th.addEventListener("click", () => {
      const key = th.dataset.key;
      state.sortDir = state.sortKey === key ? -state.sortDir : (["qr", "overall", "years_in_gen"].includes(key) ? -1 : 1);
      state.sortKey = key;
      render();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.target.matches("input, select") || $("#history").open) return;
    if (e.key === "ArrowLeft") step(1);
    if (e.key === "ArrowRight") step(-1);
  });
}

function step(delta) {
  const i = state.years.indexOf(state.year) + delta;
  if (i >= 0 && i < state.years.length) setYear(state.years[i]);
}

async function setYear(year) {
  state.year = year;
  writeHash();
  await loadYear();
}

function syncControls() {
  $("#year").value = state.year;
  const i = state.years.indexOf(state.year);
  $("#prev").disabled = i >= state.years.length - 1;
  $("#next").disabled = i <= 0;
  for (const cb of document.querySelectorAll("#makes input")) cb.checked = state.selectedMakes.has(cb.value);
}

// ------------------------------------------------------------------ rendering
function visibleRows() {
  const rows = state.data.rows.filter((r) =>
    state.selectedMakes.has(r.make) &&
    (!state.search || r.model.toLowerCase().includes(state.search)) &&
    (state.showUnscored || r.qr !== null || r.overall !== null));
  const k = state.sortKey, d = state.sortDir;
  return rows.sort((a, b) => {
    const x = a[k], y = b[k];
    if (x === y) return a.make.localeCompare(b.make) || a.model.localeCompare(b.model);
    if (x === null || x === undefined || x === "") return 1;   // blanks always last
    if (y === null || y === undefined || y === "") return -1;
    return (typeof x === "number" ? x - y : String(x).localeCompare(String(y))) * d;
  });
}

function renderBrands() {
  const tiles = state.data.brands.filter((b) => state.selectedMakes.has(b.make)).map((b) => {
    const vds = state.data.vds.find((v) => v.make === b.make);
    return el("article", { class: "tile" },
      el("h3", {}, `${b.make} · ${state.year}`),
      el("div", { class: "hero" }, fmt(b.avg_qr), el("small", {}, "avg Q&R")),
      el("dl", {},
        el("dt", {}, "Models rated"), el("dd", {}, `${b.rated} of ${b.on_sale} on sale`),
        el("dt", {}, "Best"), el("dd", {}, b.best ? `${b.best.model} (${b.best.qr})` : dash),
        el("dt", {}, "Worst"), el("dd", {}, b.worst ? `${b.worst.model} (${b.worst.qr})` : dash),
        el("dt", {}, "Avg overall"), el("dd", {}, fmt(b.avg_overall)),
        vds ? el("dt", {}, `${vds.study_year} VDS`) : null,
        vds ? el("dd", {}, `${vds.problems_per_100} problems/100 vs ${vds.industry_average} industry avg (lower is better; ${vds.surveyed_model_year} models)`) : null));
  });
  $("#brands").replaceChildren(...tiles);
}

function renderTable() {
  const rows = visibleRows();
  $("#table-title").textContent = `${state.year} ratings · ${rows.length} model${rows.length === 1 ? "" : "s"}`;
  $("#empty").hidden = rows.length > 0;
  for (const th of document.querySelectorAll("#ratings th[data-key]")) {
    th.setAttribute("aria-sort", th.dataset.key === state.sortKey ? (state.sortDir > 0 ? "ascending" : "descending") : "none");
  }
  $("#ratings tbody").replaceChildren(...rows.map((r) => {
    const scored = r.qr !== null || r.overall !== null;
    return el("tr", { class: scored ? "" : "unscored" },
      el("td", {}, r.make),
      el("td", {}, el("button", { type: "button", class: "model-link", title: "Show every year",
                                  onclick: () => openHistory(r.make, r.model) }, r.model)),
      el("td", {}, r.body_type),
      el("td", { class: "gen" }, `${r.generation} `, el("small", {}, `${r.gen_code ? r.gen_code + ", " : ""}${genYears(r)}`)),
      el("td", { class: "num" }, String(r.years_in_gen)),
      el("td", { class: "num" }, fmt(r.overall)),
      el("td", { class: `num score ${scoreClass(r.qr)}`, title: r.qr !== null ? `Q&R ${r.qr}/100` : "" }, fmt(r.qr)),
      el("td", {}, labelText(r)),
      el("td", { class: "note" }, r.note || ""),
      el("td", {}, sourceLink(r.source_url)));
  }));
}

function render() {
  syncControls();
  renderBrands();
  renderTable();
}

async function loadYear() {
  state.data = await getJSON(`/api/year?year=${state.year}`);
  render();
}

// ------------------------------------------------------------------ model history dialog
async function openHistory(make, model) {
  const d = await getJSON(`/api/model?make=${encodeURIComponent(make)}&model=${encodeURIComponent(model)}`);
  $("#history-title").textContent = `${make} ${model}`;
  $("#history-gens").textContent = "Generations: " + d.generations
    .map((g) => `${g.generation}${g.gen_code ? " (" + g.gen_code + ")" : ""} ${genYears(g)}`).join(" · ");
  const genOf = (y) => d.generations.find((g) => g.first_model_year <= y && (g.last_model_year === null || y <= g.last_model_year));
  $("#history tbody").replaceChildren(...d.ratings.map((r) =>
    el("tr", {},
      el("td", {}, String(r.year)),
      el("td", {}, genOf(r.year)?.generation ?? ""),
      el("td", { class: "num" }, fmt(r.overall)),
      el("td", { class: `num score ${scoreClass(r.qr)}` }, fmt(r.qr)),
      el("td", {}, labelText(r)),
      el("td", { class: "note" }, r.note || ""),
      el("td", {}, sourceLink(r.source_url)))));
  $("#history").showModal();
}

// ------------------------------------------------------------------ start
async function init() {
  try {
    const meta = await getJSON("/api/meta");
    state.years = meta.years;
    state.makes = meta.makes;
    if (meta.data_errors.length) {
      const b = $("#errors");
      b.append("The CSV data has problems, so the page is showing the last good version. Fix these in data/:",
               el("ul", {}, ...meta.data_errors.map((e) => el("li", {}, e))));
      b.hidden = false;
    }
    buildControls();
    readHash();
    window.addEventListener("hashchange", () => { readHash(); loadYear(); });
    await loadYear();
  } catch (err) {
    document.body.prepend(el("div", { class: "banner" }, `Could not load data: ${err.message}. Is server.py running?`));
  }
}

init();
