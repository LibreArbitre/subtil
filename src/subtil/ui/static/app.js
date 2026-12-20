// Interface de Subtil : quatre onglets au-dessus de l'API locale (/api/...).
"use strict";

// Icônes Phosphor (MIT), inlinées : aucune dépendance, fonctionne hors ligne.
const ICONS = {
  film: "M216 104H102.09L210 75.51a8 8 0 0 0 5.68-9.84l-8.16-30a15.93 15.93 0 0 0-19.42-11.13L35.81 64.74a15.75 15.75 0 0 0-9.7 7.4a15.5 15.5 0 0 0-1.55 12L32 111.56V200a16 16 0 0 0 16 16h160a16 16 0 0 0 16-16v-88a8 8 0 0 0-8-8m-23.84-64l6 22.07l-22.62 6l-28.12-16.24Zm-66.69 17.6l28.12 16.24l-36.94 9.75l-28.12-16.22Zm-79.4 44.62l-6-22.08l26.5-7L94.69 89.4ZM208 200H48v-80h160z",
  folder: "M245 110.64a16 16 0 0 0-13-6.64h-16V88a16 16 0 0 0-16-16h-69.33l-27.73-20.8a16.14 16.14 0 0 0-9.6-3.2H40a16 16 0 0 0-16 16v144a8 8 0 0 0 8 8h179.1a8 8 0 0 0 7.59-5.47l28.49-85.47a16.05 16.05 0 0 0-2.18-14.42M93.34 64l29.86 22.4A8 8 0 0 0 128 88h72v16H69.77a16 16 0 0 0-15.18 10.94L40 158.7V64Zm112 136H43.1l26.67-80H232Z",
  list: "M224 128a8 8 0 0 1-8 8h-88a8 8 0 0 1 0-16h88a8 8 0 0 1 8 8m-96-56h88a8 8 0 0 0 0-16h-88a8 8 0 0 0 0 16m88 112h-88a8 8 0 0 0 0 16h88a8 8 0 0 0 0-16M82.34 42.34L56 68.69L45.66 58.34a8 8 0 0 0-11.32 11.32l16 16a8 8 0 0 0 11.32 0l32-32a8 8 0 0 0-11.32-11.32m0 64L56 132.69l-10.34-10.35a8 8 0 0 0-11.32 11.32l16 16a8 8 0 0 0 11.32 0l32-32a8 8 0 0 0-11.32-11.32m0 64L56 196.69l-10.34-10.35a8 8 0 0 0-11.32 11.32l16 16a8 8 0 0 0 11.32 0l32-32a8 8 0 0 0-11.32-11.32",
  eye: "M247.31 124.76c-.35-.79-8.82-19.58-27.65-38.41C194.57 61.26 162.88 48 128 48S61.43 61.26 36.34 86.35C17.51 105.18 9 124 8.69 124.76a8 8 0 0 0 0 6.5c.35.79 8.82 19.57 27.65 38.4C61.43 194.74 93.12 208 128 208s66.57-13.26 91.66-38.34c18.83-18.83 27.3-37.61 27.65-38.4a8 8 0 0 0 0-6.5M128 192c-30.78 0-57.67-11.19-79.93-33.25A133.5 133.5 0 0 1 25 128a133.3 133.3 0 0 1 23.07-30.75C70.33 75.19 97.22 64 128 64s57.67 11.19 79.93 33.25A133.5 133.5 0 0 1 231.05 128c-7.21 13.46-38.62 64-103.05 64m0-112a48 48 0 1 0 48 48a48.05 48.05 0 0 0-48-48m0 80a32 32 0 1 1 32-32a32 32 0 0 1-32 32",
  subtitles: "M224 48H32a16 16 0 0 0-16 16v128a16 16 0 0 0 16 16h192a16 16 0 0 0 16-16V64a16 16 0 0 0-16-16m0 144H32V64h192zM48 136a8 8 0 0 1 8-8h16a8 8 0 0 1 0 16H56a8 8 0 0 1-8-8m160 0a8 8 0 0 1-8 8h-96a8 8 0 0 1 0-16h96a8 8 0 0 1 8 8m-48 32a8 8 0 0 1-8 8H56a8 8 0 0 1 0-16h96a8 8 0 0 1 8 8m48 0a8 8 0 0 1-8 8h-16a8 8 0 0 1 0-16h16a8 8 0 0 1 8 8",
  play: "M128 24a104 104 0 1 0 104 104A104.11 104.11 0 0 0 128 24m0 192a88 88 0 1 1 88-88a88.1 88.1 0 0 1-88 88m48.24-94.78l-64-40A8 8 0 0 0 100 88v80a8 8 0 0 0 12.24 6.78l64-40a8 8 0 0 0 0-13.56M116 153.57v-51.14L156.91 128Z",
  up: "M205.66 117.66a8 8 0 0 1-11.32 0L136 59.31V216a8 8 0 0 1-16 0V59.31l-58.34 58.35a8 8 0 0 1-11.32-11.32l72-72a8 8 0 0 1 11.32 0l72 72a8 8 0 0 1 0 11.32",
  gear: "M128 80a48 48 0 1 0 48 48a48.05 48.05 0 0 0-48-48m0 80a32 32 0 1 1 32-32a32 32 0 0 1-32 32m109.94-52.79a8 8 0 0 0-3.89-5.4l-29.83-17l-.12-33.62a8 8 0 0 0-2.83-6.08a111.9 111.9 0 0 0-36.72-20.67a8 8 0 0 0-6.46.59L128 41.85L97.88 25a8 8 0 0 0-6.47-.6a112.1 112.1 0 0 0-36.68 20.75a8 8 0 0 0-2.83 6.07l-.15 33.65l-29.83 17a8 8 0 0 0-3.89 5.4a106.5 106.5 0 0 0 0 41.56a8 8 0 0 0 3.89 5.4l29.83 17l.12 33.62a8 8 0 0 0 2.83 6.08a111.9 111.9 0 0 0 36.72 20.67a8 8 0 0 0 6.46-.59L128 214.15L158.12 231a7.9 7.9 0 0 0 3.9 1a8.1 8.1 0 0 0 2.57-.42a112.1 112.1 0 0 0 36.68-20.73a8 8 0 0 0 2.83-6.07l.15-33.65l29.83-17a8 8 0 0 0 3.89-5.4a106.5 106.5 0 0 0-.03-41.52m-15 34.91l-28.57 16.25a8 8 0 0 0-3 3c-.58 1-1.19 2.06-1.81 3.06a7.94 7.94 0 0 0-1.22 4.21l-.15 32.25a95.9 95.9 0 0 1-25.37 14.3L134 199.13a8 8 0 0 0-3.91-1h-3.83a8.1 8.1 0 0 0-4.1 1l-28.84 16.1A96 96 0 0 1 67.88 201l-.11-32.2a8 8 0 0 0-1.22-4.22c-.62-1-1.23-2-1.8-3.06a8.1 8.1 0 0 0-3-3.06l-28.6-16.29a90.5 90.5 0 0 1 0-28.26l28.52-16.28a8 8 0 0 0 3-3c.58-1 1.19-2.06 1.81-3.06a7.94 7.94 0 0 0 1.22-4.21l.15-32.25a95.9 95.9 0 0 1 25.37-14.3L122 56.87a8 8 0 0 0 4.1 1h3.64a8.1 8.1 0 0 0 4.1-1l28.84-16.1A96 96 0 0 1 188.12 55l.11 32.2a8 8 0 0 0 1.22 4.22c.62 1 1.23 2 1.8 3.06a8.1 8.1 0 0 0 3 3.06l28.6 16.29a90.5 90.5 0 0 1 .05 28.29Z",
  key: "M216.57 39.43a80 80 0 0 0-132.66 81.35L28.69 176A15.86 15.86 0 0 0 24 187.31V216a16 16 0 0 0 16 16h32a8 8 0 0 0 8-8v-16h16a8 8 0 0 0 8-8v-16h16a8 8 0 0 0 5.66-2.34l9.56-9.57A79.7 79.7 0 0 0 160 176h.1a80 80 0 0 0 56.47-136.57M224 98.1c-1.09 34.09-29.75 61.86-63.89 61.9H160a63.7 63.7 0 0 1-23.65-4.51a8 8 0 0 0-8.84 1.68L116.69 168H96a8 8 0 0 0-8 8v16H72a8 8 0 0 0-8 8v16H40v-28.69l58.83-58.82a8 8 0 0 0 1.68-8.84A63.7 63.7 0 0 1 96 95.92c0-34.14 27.81-62.8 61.9-63.89A64 64 0 0 1 224 98.1M192 76a12 12 0 1 1-12-12a12 12 0 0 1 12 12",
};
const svg = (name) => `<svg viewBox="0 0 256 256" aria-hidden="true"><path fill="currentColor" d="${ICONS[name]}"/></svg>`;
const drawIcons = (root = document) => root.querySelectorAll("i[data-icon]").forEach((i) => { i.innerHTML = svg(i.dataset.icon); });

const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const reEsc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const remember = (k, v) => { try { localStorage.setItem("subtil." + k, v); } catch (_) { /* navigation privée */ } };
const recall = (k, d = "") => { try { return localStorage.getItem("subtil." + k) ?? d; } catch (_) { return d; } };

async function api(path, options = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  if (!res.ok) {
    const text = await res.text();
    let message = text;
    try { message = JSON.parse(text).error || text; } catch (_) { message = text.replace(/<[^>]+>/g, " ").trim(); }
    throw new Error(message || res.statusText);
  }
  return res.json();
}

let CONFIG = {};
const TARGETS = ["fr", "en"];

// Onglets ---------------------------------------------------------------------------------
function show(tab) {
  document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === tab));
  remember("tab", tab);
}
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));

function targetBoxes(container, id) {
  const names = { fr: "Français", en: "Anglais" };
  container.innerHTML = TARGETS.map((t) =>
    `<label class="check"><input type="checkbox" value="${t}" checked data-target="${id}"> ${names[t]} (.${t}.srt)</label>`).join("");
}
const checkedTargets = (id) => [...document.querySelectorAll(`input[data-target="${id}"]:checked`)].map((i) => i.value);

// En-tête : modèle, crédit et clé API -----------------------------------------------------------
async function refreshCredit() {
  const el = $("#credit");
  try {
    const c = await api("/api/credit");
    el.className = "credit";
    if (!c.key) { el.textContent = "pas de clé API"; el.classList.add("none"); return; }
    if (c.error) { el.textContent = c.error; el.classList.add("none"); return; }
    if (c.provider) { el.textContent = ""; return; }
    const money = (x) => `${Number(x).toFixed(2).replace(".", ",")} $`;
    el.textContent = c.limit != null ? `${money(c.remaining)} restant sur ${money(c.limit)}` : `${money(c.usage)} consommés`;
    if (c.limit != null && c.remaining < c.limit * 0.1) el.classList.add("low");
  } catch (e) { el.textContent = ""; }
}
$("#key-open").addEventListener("click", () => { $("#key-input").value = ""; $("#key-error").hidden = true; $("#key-dialog").showModal(); });
$("#key-save").addEventListener("click", async (ev) => {
  ev.preventDefault();
  try {
    await api("/api/key", { method: "PUT", body: JSON.stringify({ key: $("#key-input").value }) });
    $("#key-dialog").close();
    refreshCredit();
  } catch (e) { $("#key-error").textContent = e.message; $("#key-error").hidden = false; }
});

// Film ------------------------------------------------------------------------------------
let current = { folder: "", video: "", probe: null };

async function browse(folder, query = "") {
  const list = $("#film-list");
  const filter = $("#film-filter");
  try {
    const data = await api("/api/browse?path=" + encodeURIComponent(folder) + "&q=" + encodeURIComponent(query));
    // Un film collé tel quel : son dossier n'est pas lu, la liste ne montre que lui.
    current.folder = data.single ? data.parent : data.path;
    $("#film-path").value = data.path;
    if (data.path) remember("folder", data.path);
    $("[data-up=film]").dataset.parent = data.parent ?? "";
    if (!query) filter.value = "";
    filter.hidden = data.single || !data.path || (data.total <= 30 && !query);
    const shown = data.dirs.length + data.videos.length;
    list.innerHTML = data.dirs.map((d) =>
      `<li data-dir="${esc(d)}"><i data-icon="folder"></i><span class="name">${esc(d)}</span></li>`).join("") +
      data.videos.map((v) => `<li data-video="${esc(v.name)}"><i data-icon="film"></i><span class="name">${esc(v.name)}</span>` +
        v.srt.map((s) => `<span class="tag srt">${esc(s)}</span>`).join("") + "</li>").join("") +
      (data.single ? `<li class="more" data-dir="."><i data-icon="folder"></i><span class="name">Voir le reste du dossier</span></li>` : "") +
      (shown < data.total ? `<li class="hint">${shown} sur ${data.total.toLocaleString("fr-FR")} affichés : filtrer par nom pour trouver les autres</li>` : "") ||
      `<li class="hint">${query ? "Aucun nom ne correspond" : "Dossier vide"}</li>`;
    drawIcons(list);
    if (data.select) {
      list.querySelector("li[data-video]")?.classList.add("selected");
      selectFilm(join(current.folder, data.select));
    }
  } catch (e) { list.innerHTML = `<li class="warn">${esc(e.message)}</li>`; }
}
let filterTimer = null;
$("#film-filter").addEventListener("input", (ev) => {
  clearTimeout(filterTimer);
  filterTimer = setTimeout(() => browse(current.folder, ev.target.value.trim()), 250);
});
const join = (folder, name) => folder ? folder.replace(/[\\/]$/, "") + "/" + name : name;
$("#film-list").addEventListener("click", (ev) => {
  const li = ev.target.closest("li");
  if (!li) return;
  if (li.dataset.dir) browse(li.dataset.dir === "." ? current.folder : join(current.folder, li.dataset.dir));
  if (li.dataset.video) {
    document.querySelectorAll("#film-list li").forEach((x) => x.classList.toggle("selected", x === li));
    selectFilm(join(current.folder, li.dataset.video));
  }
});
$("[data-go=film]").addEventListener("click", () => browse($("#film-path").value.trim()));
$("#film-path").addEventListener("keydown", (ev) => { if (ev.key === "Enter") browse($("#film-path").value.trim()); });
$("[data-up=film]").addEventListener("click", (ev) => browse(ev.currentTarget.dataset.parent || ""));

async function selectFilm(path) {
  current.video = path;
  $("#film-title").textContent = path.split(/[\\/]/).pop();
  $("#film-hint").textContent = "Lecture des pistes...";
  $("#film-hint").hidden = false;
  $("#film-form").hidden = true;
  current.probe = null;
  $("#film-estimate").textContent = "";
  try {
    const p = await api("/api/probe?path=" + encodeURIComponent(path));
    current.probe = p;
    $("#film-tracks").innerHTML = p.tracks.map((t) =>
      `<tr class="${t.index === p.suggested ? "suggested" : ""}"><td><input type="radio" name="track" value="${t.index}"
        ${t.index === p.suggested ? "checked" : ""}></td><td>${t.index}</td><td>${esc(t.language || "?")} (${esc(t.language_name)})</td>
        <td>${esc(t.codec)} ${esc(t.channel_layout || t.channels + " canaux")}</td><td>${esc(t.title || "")}</td>
        <td>${t.index === p.suggested ? "VO proposée" : ""}</td></tr>`).join("");
    if (p.suggested == null && p.tracks.length) $("#film-tracks input").checked = true;
    $("#film-doubt").hidden = !p.doubt;
    $("#film-doubt").textContent = p.doubt ? `À vérifier : ${p.doubt}` : "";
    syncLanguage();
    showEstimate();
    const embedded = p.embedded.length ? ` Sous-titres déjà intégrés : ${p.embedded.join(", ")}.` : "";
    const minutes = Math.round(p.duration / 60);
    const length = minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")}`;
    $("#film-hint").textContent = `Durée ${length}.${embedded}`;
    $("#film-form").hidden = false;
  } catch (e) { $("#film-hint").textContent = "Erreur : " + e.message; }
}
function syncLanguage() {
  const index = Number(document.querySelector("input[name=track]:checked")?.value ?? 0);
  const track = current.probe?.tracks.find((t) => t.index === index);
  const select = $("#film-language");
  const iso = Object.keys(CONFIG.languages || {}).find((c) => track && (c === track.language || CONFIG.languages[c] === track.language_name));
  select.value = iso || "";
}
$("#film-tracks").addEventListener("change", () => { syncLanguage(); showEstimate(); });

// Durée et coût attendus, selon la piste (déjà transcrite ou non) et les langues cochées.
function showEstimate() {
  const index = document.querySelector("input[name=track]:checked")?.value;
  const texts = current.probe?.estimates?.[index];
  const vo = $("#film-language").value;
  $("#film-estimate").textContent = texts ? "Estimation : " + texts[checkedTargets("film").filter((t) => t !== vo).length] : "";
}
$("#film-targets").addEventListener("change", showEstimate);
$("#film-language").addEventListener("change", showEstimate);

$("#film-run").addEventListener("click", async () => {
  const track = document.querySelector("input[name=track]:checked");
  const language = $("#film-language").value;
  if (!language) { alert("Préciser la langue de la VO."); return; }
  const targets = checkedTargets("film");
  if (targets.some((t) => t !== language) && !$("#film-allow-text").checked) {
    if (!confirm("La traduction envoie le texte des dialogues au service de traduction. Autoriser pour ce film ?")) return;
    $("#film-allow-text").checked = true;
  }
  const job = await api("/api/films", { method: "POST", body: JSON.stringify({
    path: current.video, track: Number(track.value), language, targets,
    allow_text: $("#film-allow-text").checked, allow_images: $("#film-allow-images").checked,
    speakers: $("#film-speakers").checked, songs: $("#film-songs").value, bilingual: $("#film-bilingual").checked,
    context: $("#film-context").value,
    output_dir: $("#film-output").value.trim() || null,
  }) });
  remember("output", $("#film-output").value.trim());
  openJob(job.id);
  show("taches");
});

$("#film-review").addEventListener("click", () => {
  openReview(current.video, $("#film-output").value.trim());
  show("relecture");
});

// Dossier ----------------------------------------------------------------------------------
async function startBatch(dryRun) {
  const folder = $("#lot-path").value.trim();
  if (!folder) return;
  const targets = checkedTargets("lot");
  if (!dryRun && !$("#lot-allow-text").checked && !confirm("Sans autorisation d'envoyer le texte, seuls les sous-titres de la VO seront produits. Continuer ?")) return;
  const job = await api("/api/lots", { method: "POST", body: JSON.stringify({
    folder, targets, dry_run: dryRun, recursive: $("#lot-recursive").checked,
    allow_text: $("#lot-allow-text").checked, songs: $("#lot-songs").value, bilingual: $("#lot-bilingual").checked,
    output_dir: $("#lot-output").value.trim() || null,
  }) });
  if (dryRun) { waitPlan(job.id); } else { openJob(job.id); show("taches"); }
}
$("#lot-plan").addEventListener("click", () => startBatch(true));
$("#lot-run").addEventListener("click", () => startBatch(false));
async function waitPlan(id) {
  const table = $("#lot-table");
  table.hidden = false;
  table.tBodies[0].innerHTML = `<tr><td colspan="4" class="hint">Analyse du dossier (détection de langue comprise)...</td></tr>`;
  const job = await api(`/api/jobs/${id}`);
  if (job.status === "en attente" || job.status === "en cours") { setTimeout(() => waitPlan(id), 1500); return; }
  const items = job.outputs.map((o) => JSON.parse(o));
  table.tBodies[0].innerHTML = items.map((i) => `<tr><td>${esc(i.file.split(/[\\/]/).pop())}</td><td>${esc(i.status)}</td>
    <td>${i.track != null ? `piste ${i.track} (${esc(i.language)})` : ""}</td><td>${esc(i.detail)}</td></tr>`).join("") ||
    `<tr><td colspan="4">${esc(job.error || "Aucun film")}</td></tr>`;
}

// Tâches ------------------------------------------------------------------------------------
let watched = null;
let since = 0;
async function refreshJobs() {
  const jobs = await api("/api/jobs");
  const running = jobs.filter((j) => j.status === "en cours" || j.status === "en attente").length;
  $("#running").hidden = !running;
  $("#running").textContent = running;
  $("#job-list").innerHTML = jobs.map((j) => `<li data-job="${j.id}" class="${j.id === watched ? "selected" : ""}">
    <span class="name">${esc({ film: "Film", lot: "Lot", plan: "Plan" }[j.kind])} : ${esc(j.label)}</span>
    <span class="status ${esc(j.status)}">${esc(j.status)}</span>
    <small>${new Date(j.created * 1000).toLocaleTimeString()}${j.error ? " · " + esc(j.error) : ""}</small></li>`).join("") ||
    `<li class="hint">Aucune tâche pour l'instant.</li>`;
}
$("#job-list").addEventListener("click", (ev) => { const li = ev.target.closest("li[data-job]"); if (li) openJob(li.dataset.job); });
function openJob(id) {
  watched = id;
  since = 0;
  $("#job-log").textContent = "";
  $("#job-outputs").innerHTML = "";
  pollJob();
}
async function pollJob() {
  if (!watched) return;
  const id = watched;
  const job = await api(`/api/jobs/${id}?since=${since}`);
  if (id !== watched) return;
  $("#job-title").textContent = `${job.label} : ${job.status}`;
  const log = $("#job-log");
  const atBottom = log.scrollTop + log.clientHeight >= log.scrollHeight - 20;
  log.textContent += job.log.map((l) => l + "\n").join("");
  since = job.next;
  if (atBottom) log.scrollTop = log.scrollHeight;
  if (job.status === "fini" && job.kind === "film") {
    $("#job-outputs").innerHTML = `<button class="primary" data-review="${esc(job.params.path)}" data-dir="${esc(job.params.output_dir || "")}">
      <i data-icon="eye"></i>Relire</button>` + job.outputs.map((o) => `<span class="tag srt">${esc(o.split(/[\\/]/).pop())}</span>`).join("");
    drawIcons($("#job-outputs"));
  }
  if (job.status === "en attente" || job.status === "en cours") setTimeout(pollJob, 1500);
  refreshJobs();
}
$("#job-outputs").addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-review]");
  if (b) { openReview(b.dataset.review, b.dataset.dir); show("relecture"); }
});

// Relecture et corrections -----------------------------------------------------------------
let review = { path: "", dir: "", texts: {} };
let toolsLang = "fr";  // langue des outils : la dernière corrigée, le français d'abord
const clock = (s) => { const m = Math.floor(s / 60); return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}:${(s % 60).toFixed(1).padStart(4, "0")}`; };
const shownText = (t) => esc(t).replace(/&lt;(\/?)i&gt;/g, "<$1i>");  // chansons en italique

async function openReview(path, dir = "") {
  review = { path, dir, texts: {} };
  $("#review-title").textContent = "Relecture : " + path.split(/[\\/]/).pop();
  const data = await api(`/api/review?path=${encodeURIComponent(path)}&dir=${encodeURIComponent(dir)}`);
  const langs = Object.keys(data.languages);
  if (!langs.length) { $("#review-hint").textContent = "Aucun sous-titre trouvé pour ce film."; $("#review-hint").hidden = false; return; }
  $("#review-hint").hidden = true;
  $("#review-legend").hidden = false;
  const vo = langs.find((l) => !TARGETS.includes(l)) || langs[0];
  const order = [vo, ...langs.filter((l) => l !== vo)];
  const base = data.languages[vo];
  const others = order.slice(1).map((l) => data.languages[l]);
  // Outils de correction : une langue de traduction choisie, et ce qu'on peut y annuler.
  const translations = order.slice(1).filter((l) => l in data.undo);
  const chosen = translations.includes(toolsLang) ? toolsLang : translations[0];
  $("#tools-lang").innerHTML = translations.map((l) => `<option value="${l}" ${l === chosen ? "selected" : ""}>${esc(l)}</option>`).join("");
  $("#review-tools").hidden = !translations.length;
  review.undo = data.undo;
  showUndo();
  const toCheck = (c) => c.unsure || c.misheard.length > 0;
  const NO_SPACE = ["zh", "ja", "yue", "th", "lo", "my", "km"]; // comme languages.NO_SPACE_LANGUAGES
  const cell = (c, lang) => {
    if (!c) return "<td></td>";
    const editable = lang !== vo && translations.includes(lang);
    const cls = ["sub", c.fast ? "fast" : "", c.long ? "long" : "", toCheck(c) ? "unsure" : "",
      editable ? "editable" : "", c.original !== null ? "edited" : ""].join(" ");
    let text = c.text ? shownText(c.text) : "<em>(retiré)</em>";
    // Mots que le moteur a peut-être mal entendus, pris en entier (« I » pas dans « Ikke »).
    // ... sauf dans les langues écrites sans espaces, où il n'y a pas de mot entier à chercher.
    const glued = NO_SPACE.includes(lang);
    for (const w of c.words) text = text.replace(glued ? new RegExp(`()(${reEsc(esc(w))})`)
      : new RegExp(`(^|\\s)(${reEsc(esc(w))})(?=\\s|$)`), "$1<mark>$2</mark>");
    const notes = [c.text ? `${c.cps} car./s` : "", c.dialogue ? "dialogue" : "", c.unsure ? "transcription incertaine" : "", ...c.misheard]
      .filter(Boolean).map(esc).join(" · ");
    // VO en arabe, hébreu, persan... : sens d'écriture déduit du texte.
    if (!editable) return `<td class="${cls}" dir="auto">${text}<small>${notes}</small></td>`;
    review.texts[`${lang}|${c.start}`] = c.text;
    const restore = c.original !== null
      ? `<small class="edit-note">corrigé · <button class="link" data-restore title="${esc(c.original)}">Rétablir la traduction d'origine</button></small>` : "";
    return `<td class="${cls}" data-lang="${lang}" data-start="${c.start}">${text}<small>${notes}</small>${restore}</td>`;
  };
  const near = (list, c) => list.find((x) => Math.abs(x.start - c.start) < 0.05) || null;
  $("#review-table").innerHTML = `<thead><tr><th>Temps</th>${order.map((l) => `<th>${esc(l)}</th>`).join("")}</tr></thead><tbody>` +
    base.map((c) => {
      const row = [c, ...others.map((list) => near(list, c))];
      // VO : seulement les doutes de transcription (sa vitesse de lecture est celle des acteurs, rien à corriger).
      const flagged = toCheck(c) || row.slice(1).some((x) => x && (x.fast || x.long));
      return `<tr data-flagged="${flagged}"><td class="time">${clock(c.start)}</td>${row.map((x, i) => cell(x, order[i])).join("")}</tr>`;
    }).join("") + "</tbody>";
  applyFilter();
}
function applyFilter() {
  const only = $("#review-only").checked;
  document.querySelectorAll("#review-table tbody tr").forEach((tr) => { tr.hidden = only && tr.dataset.flagged !== "true"; });
}
$("#review-only").addEventListener("change", applyFilter);

// Recharge la relecture après une correction, sans perdre la position dans le film.
async function reloadReview() {
  const wrap = $(".review-wrap"), top = wrap.scrollTop;
  await openReview(review.path, review.dir);
  wrap.scrollTop = top;
}
const target = (body) => JSON.stringify({ path: review.path, dir: review.dir, ...body });
function showUndo() {
  const n = (review.undo || {})[$("#tools-lang").value] || 0;
  $("#undo-run").disabled = !n;
  $("#undo-run").textContent = n ? `Annuler la dernière modification (${n})` : "Rien à annuler";
}
$("#tools-lang").addEventListener("change", () => { toolsLang = $("#tools-lang").value; showUndo(); });

$("#review-table").addEventListener("click", async (ev) => {
  const td = ev.target.closest("td.editable");
  if (!td) return;
  const lang = td.dataset.lang, start = Number(td.dataset.start);
  toolsLang = lang;  // « Annuler la dernière modification » vise la langue qu'on corrige
  if (ev.target.closest("[data-restore]")) {
    try { await api("/api/restore", { method: "POST", body: target({ language: lang, start }) }); await reloadReview(); }
    catch (e) { $("#tools-status").textContent = "Erreur : " + e.message; }
    return;
  }
  if (td.querySelector("textarea")) return;
  const before = td.innerHTML;
  td.innerHTML = `<textarea rows="2" spellcheck="true" lang="${lang}"></textarea>
    <div class="edit-actions"><button class="primary" data-act="save">Enregistrer</button><button data-act="cancel">Annuler</button>
    <span class="hint">Ctrl+Entrée enregistre, Échap annule. Vide : le sous-titre est retiré.</span></div>`;
  const area = td.querySelector("textarea");
  area.value = review.texts[`${lang}|${td.dataset.start}`];
  area.focus();
  const cancel = () => { td.innerHTML = before; };
  const save = async () => {
    const text = area.value.trim();
    if (!text && !confirm("Retirer ce sous-titre ? Il pourra être rétabli.")) return;
    try {
      await api("/api/cue", { method: "PUT", body: target({ language: lang, start, text }) });
      $("#tools-status").textContent = "";
      await reloadReview();
    }
    catch (e) { $("#tools-status").textContent = "Erreur : " + e.message; }
  };
  td.querySelector("[data-act=save]").addEventListener("click", (e) => { e.stopPropagation(); save(); });
  td.querySelector("[data-act=cancel]").addEventListener("click", (e) => { e.stopPropagation(); cancel(); });
  area.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.ctrlKey) { e.preventDefault(); save(); }
    if (e.key === "Escape") cancel();
  });
});

$("#replace-run").addEventListener("click", async () => {
  const body = { language: $("#tools-lang").value, find: $("#replace-find").value, replace: $("#replace-with").value };
  if (!body.find.trim()) { $("#tools-status").textContent = "Indiquez le mot à remplacer."; return; }
  try {
    const preview = await api("/api/replace", { method: "POST", body: target(body) });
    if (!preview.count) { $("#tools-status").textContent = `« ${body.find.trim()} » ne figure dans aucun sous-titre ${body.language}.`; return; }
    const examples = preview.examples.map((t) => "  " + t.replace(/\n/g, " ")).join("\n");
    if (!confirm(`${preview.count} sous-titre(s) ${body.language} modifié(s), par exemple :\n\n${examples}\n\nConfirmer ? (annulable)`)) return;
    await api("/api/replace", { method: "POST", body: target({ ...body, apply: true }) });
    $("#tools-status").textContent = `${preview.count} sous-titre(s) corrigé(s).`;
    await reloadReview();
  } catch (e) { $("#tools-status").textContent = "Erreur : " + e.message; }
});

$("#undo-run").addEventListener("click", async () => {
  try {
    const r = await api("/api/undo", { method: "POST", body: target({ language: $("#tools-lang").value }) });
    $("#tools-status").textContent = `${r.count} sous-titre(s) rétabli(s).`;
    await reloadReview();
  } catch (e) { $("#tools-status").textContent = "Erreur : " + e.message; }
});

// Démarrage ----------------------------------------------------------------------------------
(async function init() {
  drawIcons();
  targetBoxes($("#film-targets"), "film");
  targetBoxes($("#lot-targets"), "lot");
  CONFIG = await api("/api/config");
  $("#film-language").innerHTML = `<option value="">(choisir)</option>` +
    Object.entries(CONFIG.languages).map(([c, n]) => `<option value="${c}">${esc(n)} (${c})</option>`).join("");
  $("#model").textContent = CONFIG.model ? `Traduction : ${CONFIG.model}` : "Aucun modèle de traduction";
  $("#film-allow-text").checked = CONFIG.allow_text;
  $("#film-allow-images").checked = CONFIG.allow_images;
  $("#film-speakers").checked = CONFIG.speakers;
  $("#lot-allow-text").checked = CONFIG.allow_text;
  $("#film-songs").value = $("#lot-songs").value = CONFIG.songs;
  $("#film-bilingual").checked = $("#lot-bilingual").checked = CONFIG.bilingual;
  $("#film-output").value = recall("output");
  $("#lot-output").value = recall("output");
  show(recall("tab", "film"));
  browse(recall("folder"));
  refreshCredit();
  refreshJobs();
  setInterval(refreshJobs, 5000);
})();
