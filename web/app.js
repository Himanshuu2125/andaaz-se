const $ = (s) => document.querySelector(s);
const clock = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const hindi = (s) => /[\u0900-\u097f]/.test(s);
// All text goes in as text, never as HTML: it comes from a video and an AI model.
function el(tag, cls, text, ...kids) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) { e.textContent = text; if (hindi(text)) e.lang = "hi"; }
  e.append(...kids.filter(Boolean));
  return e;
}
const NAME = document.title;
function show(id, title = NAME) {
  if ($("#" + id).hidden) scrollTo(0, 0);
  ["home", "wait", "recipe"].forEach((x) => ($("#" + x).hidden = x !== id));
  document.title = title;
}

async function api(path, body) {
  const token = sessionStorage.token, headers = token ? { Authorization: "Bearer " + token } : {};
  const r = await fetch("/api/" + path, body ? { method: "POST", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify(body) } : { headers });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401) delete sessionStorage.token;
  if (!r.ok) throw Object.assign(new Error(data.error || "Something went wrong. Please try again."), { status: r.status });
  return data;
}

// ---------- sign in: Cognito's own page, then a one-time code swapped for a token (PKCE) ----------
let setup;
const base64url = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const random = () => base64url(crypto.getRandomValues(new Uint8Array(32)));
const here = () => location.origin + "/";
async function signIn() {
  sessionStorage.secret = random(); sessionStorage.state = random();
  const proof = base64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(sessionStorage.secret)));
  location.href = `${setup.signin}/oauth2/authorize?` + new URLSearchParams({ response_type: "code", client_id: setup.client, redirect_uri: here(),
    scope: "openid email aws.cognito.signin.user.admin", state: sessionStorage.state, code_challenge: proof, code_challenge_method: "S256" });
}
async function backFromSignIn() {
  const q = new URLSearchParams(location.search), { secret, state } = sessionStorage;
  if (!q.has("code") && !q.has("error")) return;
  history.replaceState(null, "", "/" + location.hash);
  delete sessionStorage.secret; delete sessionStorage.state;
  if (!q.has("code") || !state || q.get("state") !== state) throw new Error();
  const r = await fetch(`${setup.signin}/oauth2/token`, { method: "POST", body: new URLSearchParams({ grant_type: "authorization_code",
    client_id: setup.client, code: q.get("code"), redirect_uri: here(), code_verifier: secret }) });
  if (!r.ok) throw new Error();
  sessionStorage.token = (await r.json()).access_token;
}
function signOut() {
  delete sessionStorage.token;
  location.href = `${setup.signin}/logout?` + new URLSearchParams({ client_id: setup.client, logout_uri: here() });
}

// ---------- home ----------
async function home() {
  show("home");
  const file = $("#file"), drop = $("#drop"), err = $("#homeErr"), go = $("#add .btn");
  err.textContent = setup.failed ? "We could not reach our server. Refresh the page." : "";
  let me;
  if (sessionStorage.token) me = await api("mine").catch((x) => { err.textContent = x.status === 401 ? "" : x.message; });
  $("#door").hidden = !!me; $("#add").hidden = $("#signout").hidden = !me; $("#mine").hidden = !me?.recipes.length;
  $("#signin").hidden = !setup.signin; $("#signin").onclick = signIn; $("#signout").onclick = signOut;
  $("#sample").hidden = !setup.sample; $("#sample").href = "#" + setup.sample;
  if (!me) return;
  $("#left").textContent = me.left ? `${me.left} ${me.left === 1 ? "video" : "videos"} left today` : "No videos left today. Come back tomorrow.";
  go.disabled = !me.left;
  $("#mineList").replaceChildren(...me.recipes.map((r) => Object.assign(el("a", "row", r.title || "Not finished yet"), { href: "#" + r.id })));
  const picked = () => { if (file.files[0]) $("#fileName").textContent = file.files[0].name; };
  file.onchange = picked;
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); file.files = e.dataTransfer.files; picked(); };
  $("#add").onsubmit = async (e) => {
    e.preventDefault();
    const video = file.files[0];
    err.textContent = !video ? "Choose a video first." : video.type && !video.type.startsWith("video/") ? "That file is not a video." : video.size > 300 * 1048576 ? "That video is over 300 MB. Try a shorter one." : "";
    if (err.textContent) return;
    go.disabled = true;
    try {
      const { id, url, fields } = await api("upload", {});
      await send(url, fields, video, (p) => (go.textContent = `Uploading ${p}%`));
      await api("start", { id });
      location.hash = id;
    } catch (x) { err.textContent = x.message; }
    go.disabled = false; go.textContent = "Write her recipe";
  };
}
const send = (url, fields, video, progress) => new Promise((ok, no) => {
  const form = new FormData(), x = new XMLHttpRequest();
  Object.entries(fields).forEach(([k, v]) => form.append(k, v));
  form.append("file", video);
  x.upload.onprogress = (e) => progress(Math.round((e.loaded / e.total) * 100));
  x.onload = () => (x.status < 300 ? ok() : no(new Error("The video did not upload. Please try again.")));
  x.onerror = () => no(new Error("The connection dropped. Please try again."));
  x.open("POST", url); x.send(form);
});

// ---------- while it works ----------
const STAGES = [["prepare", "Getting the video ready"], ["listen", "Listening to her words"], ["watch", "Watching the whole video"],
  ["look", "Looking closely where she was vague"], ["write", "Writing it, then checking it like a first-time cook"]];
function waiting(stage, why) {
  show("wait", "Reading her video, Andaaz Se");
  $("#opening").hidden = true;
  const at = STAGES.findIndex(([k]) => k === stage), failed = stage === "failed";
  $("#waitTitle").textContent = failed ? "We could not read this video" : "Reading her video";
  $("#waitLead").textContent = failed ? why || "Our AI helpers may be busy or out of free use for today. Please try again later." : "This takes about 5 to 15 minutes. You can close this page and open the same link later.";
  $("#again").hidden = !failed;
  $("#stages").replaceChildren(...(failed ? [] : STAGES.map(([, text], n) => el("li", n < at ? "done" : n === at ? "now" : "", text))));
}

function opening() {
  show("wait", "Opening the recipe, Andaaz Se");
  $("#waitTitle").textContent = "Opening the recipe"; $("#waitLead").textContent = "";
  $("#again").hidden = true; $("#opening").hidden = false; $("#stages").replaceChildren();
}

// ---------- the recipe ----------
const SOURCE = { said: "She said it", seen: "She showed it", caption: "On screen" };
const v = $("#v");
let data, steps = [], moments = [], picked;

function at(t, small, text, play = true) {
  picked = { t, small, text };
  seek(t);
  if (play) want(true);
}
// The line under the video follows the video: what you picked, else the last thing she said or showed in these few seconds.
const near = (m, now) => m && now >= m.t - 0.3 && now < m.t + 6;
let shown;
function follow(now) {
  if (!near(picked, now)) picked = null;
  const m = picked || moments.findLast((x) => near(x, now)) || null;
  if (m === shown) return;
  shown = m;
  $("#said").className = !m || hindi(m.text) ? "said" : "said en";
  $("#said").replaceChildren(...(m ? [el("small", "", `${m.small}, ${clock(m.t)}`), el("span", "", m.text)] : []));
  document.querySelectorAll("[data-t]").forEach((e) => e.classList.toggle("on", !!m && e.dataset.t.split(" ").includes(String(m.t))));
}
// a button that jumps to one moment of her video
function jump(node, e, small, text) {
  node.dataset.t = e.t;
  node.onclick = () => at(e.t, small, text);
  return node;
}
const quote = (list) => list.find((e) => e.kind === "said")?.quote || "";

function ingredient(i) {
  const ask = i.source === "unknown", e = i.evidence.find((x) => x.kind === i.source) || i.evidence[0], said = quote(i.evidence), from = ask ? "Not clear" : SOURCE[i.source];
  const row = el(e ? "button" : "div", "row", "", el("b", "", i.name), el("span", ask ? "amt q" : "amt", ask ? "Ask Dadi" : i.amount),
    el("span", "hi", said || i.name_hi), e && el("span", ask ? "pill q" : "pill", `${from}, ${clock(e.t)}`));
  return e ? jump(row, e, from, e.kind === "said" ? e.quote : ask ? i.name : `${i.name}, ${i.amount}`) : row;
}
function sentence(text) {
  text = text.trim().replace(/^(ready )?when:?\s+/i, "");
  return text[0].toUpperCase() + text.slice(1) + (/[.!?।]$/.test(text) ? "" : ".");
}
function readyWhen(s) {
  const said = quote(s.done_when?.evidence || []);
  return [s.done_when && el("div", "look", "", el("strong", "", `Ready when: ${sentence(s.done_when.text)}`), said && el("span", "hi", `“${said}”`)),
    s.safety && el("p", "safe", `Safety tip, not from her video: ${s.safety}`)].filter(Boolean);
}
function step(s) {
  const e = s.evidence[0];
  return el("div", "step", "", el("span", "", String(s.n)), el("div", "", "", el("p", "", s.text), ...readyWhen(s),
    e && jump(el("button", "pill", clock(e.t)), e, "This step", s.text)));
}
function doubt(d) {
  const e = d.evidence[0], said = quote(d.evidence), img = e && data.photos[e.photo] && el("img");
  if (img) { img.src = data.photos[e.photo]; img.alt = ""; img.loading = "lazy"; }
  const name = d.about[0].toUpperCase() + d.about.slice(1);
  return el("article", img ? "doubt" : "doubt bare", "", img,
    el("div", "why", "", el("h3", "", name), said && el("span", "hi", said), el("p", "", d.why), e && jump(el("button", "pill", clock(e.t)), e, "Not clear", said || name)),
    el("div", "ques", "", el("small", "", "Just ask her"), el("div", "hi", d.question_hi), el("em", "", d.question_en)));
}

function recipe(d) {
  data = d; steps = d.recipe.steps;
  const r = d.recipe;
  show("recipe", `${r.title.text}, Andaaz Se`);
  $("#title").textContent = r.title.text;
  $("#count").textContent = r.ask_dadi.length;
  $("#ingredients").replaceChildren(...r.ingredients.map(ingredient));
  $("#steps").replaceChildren(...steps.map(step), ...(r.notes.length ? [el("p", "tail", "Good to know")] : []), ...r.notes.map((n) => el("p", "note", n.text)));
  $("#ask").replaceChildren(...(r.ask_dadi.length ? [el("p", "note", "She never made these clear, so we don’t pretend to know. Ask her when you’re with her."), ...r.ask_dadi.map(doubt)] : [el("p", "note", "Nothing left to ask. She made it all clear.")]));
  const tabs = [...document.querySelectorAll("[data-tab]")];
  const open = (name) => tabs.forEach((t) => { const on = t.dataset.tab === name; t.setAttribute("aria-selected", on); $("#" + t.dataset.tab).hidden = !on; });
  tabs.forEach((t, n) => {
    t.onclick = () => { open(t.dataset.tab); $("#" + t.dataset.tab).scrollTop = 0; const top = $("#title").getBoundingClientRect().bottom + scrollY - $(".stage").offsetHeight; if (scrollY > top) scrollTo(0, top); };
    t.onkeydown = (e) => { const to = tabs[n + (e.key === "ArrowRight") - (e.key === "ArrowLeft")]; if (to && to !== t) { to.focus(); to.click(); } };
  });
  open("ingredients");
  document.querySelectorAll(".list").forEach((x) => (x.scrollTop = 0));

  moments = [...r.ingredients.filter((i) => i.evidence[0]).map((i) => [i.evidence.find((x) => x.kind === i.source) || i.evidence[0], i.source === "unknown", i.name]),
    ...r.ask_dadi.filter((q) => q.kind !== "vessel" && q.evidence[0]).map((q) => [q.evidence[0], true, q.about])]
    .map(([e, ask, name]) => ({ t: e.t, ask, name, small: ask ? "Not clear" : SOURCE[e.kind], text: e.quote || name })).sort((x, y) => x.t - y.t);
  const first = r.ingredients.find((i) => i.evidence[0] && i.source === "said");
  picked = null; shown = undefined;
  $("#line").setAttribute("aria-valuemax", Math.round(d.length)); $("#loaded").style.width = 0; paint(0); dots();
  load(d.video, first ? first.evidence[0].t : 0);
  if (first) picked = { t: first.evidence[0].t, small: SOURCE[first.evidence[0].kind], text: quote(first.evidence) || first.name };
}
// Moments too close to tell apart on this screen share one dot.
function dots() {
  const wide = $("#line").clientWidth, groups = [];
  if (!wide || !data) return;
  for (const m of moments) {
    const g = groups.at(-1);
    if (g && ((m.t - g[0].t) / data.length) * wide < 20) g.push(m); else groups.push([m]);
  }
  $("#line").querySelectorAll(".dot").forEach((x) => x.remove());
  for (const g of groups) {
    const m = g[0], b = el("button", g.every((x) => x.ask) ? "dot q" : "dot");
    b.dataset.t = [...new Set(g.map((x) => x.t))].join(" "); b.tabIndex = -1;
    b.play = () => at(m.t, m.small, m.text);
    b.onclick = (e) => { if (!e.detail) b.play(); }; // a mouse or finger is handled by the line, so a dot can be dragged too
    b.style.left = `${(m.t / data.length) * 100}%`;
    b.setAttribute("aria-label", `${[...new Set(g.map((x) => x.name))].join(", ")}, ${clock(m.t)}`);
    b.classList.toggle("on", !!shown && g.some((x) => x.t === shown.t));
    $("#line").append(b);
  }
}
new ResizeObserver(dots).observe($("#line"));
new ResizeObserver(() => document.documentElement.style.setProperty("--stage", $(".stage").offsetHeight + "px")).observe($(".stage"));
// ---------- the player ----------
// The button shows what you asked for at once. If the video has not arrived yet, a spinner says so.
let wanted = false, dragging = false;
function load(src, t) {
  v.onloadedmetadata = () => { v.onloadedmetadata = null; seek(t); if (wanted) want(true); };
  v.src = src;
}
function want(on) {
  wanted = on;
  $("#play").classList.toggle("on", on); $("#play").setAttribute("aria-label", on ? "Pause" : "Play");
  if (on) v.play().catch((e) => { if (e.name === "NotAllowedError") want(false); }); else v.pause();
  loading();
}
const loading = () => ($("#spin").hidden = !((wanted || v.seeking) && v.readyState < 3));
["waiting", "seeking", "seeked", "playing", "canplay", "loadeddata", "stalled"].forEach((e) => v.addEventListener(e, loading));
v.addEventListener("pause", () => { if (wanted && !v.seeking && !v.ended && v.readyState > 2) want(false); });
v.addEventListener("play", () => { if (!wanted) want(true); });
v.addEventListener("ended", () => want(false));

function paint(t = v.currentTime) {
  if (!data) return;
  const part = `${Math.min(100, (t / data.length) * 100)}%`;
  $("#fill").style.width = part; $("#knob").style.left = part;
  follow(t);
  $("#clock").textContent = `${clock(t)} / ${clock(data.length)}`;
  $("#line").setAttribute("aria-valuenow", Math.round(t)); $("#line").setAttribute("aria-valuetext", clock(t));
}
function seek(t) {
  t = Math.max(0, Math.min(data.length - 0.1, t));
  v.currentTime = t; paint(t);
}
v.ontimeupdate = () => { if (!dragging) paint(); };
v.onprogress = () => {
  let end = 0;
  for (let i = 0; i < v.buffered.length; i++) if (v.buffered.start(i) <= v.currentTime + 1) end = Math.max(end, v.buffered.end(i));
  if (data) $("#loaded").style.width = `${(end / data.length) * 100}%`;
};
$("#play").onclick = v.onclick = () => want(!wanted);
$("#back10").onclick = () => seek(v.currentTime - 10);
$("#on10").onclick = () => seek(v.currentTime + 10);
$("#full").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : $(".stage").requestFullscreen ? $(".stage").requestFullscreen() : v.webkitEnterFullscreen?.());

const line = $("#line"), tip = $("#tip");
const under = (e) => { const b = line.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - b.left) / b.width)) * data.length; };
function hint(e, dot) {
  const t = under(e), wide = line.clientWidth;
  tip.hidden = false; tip.textContent = dot ? dot.getAttribute("aria-label") : clock(t);
  const half = tip.offsetWidth / 2;
  tip.style.left = `${Math.max(half, Math.min(wide - half, (t / data.length) * wide))}px`;
}
let press; // where the finger went down, and on which dot
line.onpointerdown = (e) => {
  if (!data || e.button) return;
  const dot = e.target.closest(".dot");
  press = { x: e.clientX, dot }; line.setPointerCapture(e.pointerId);
  if (!dot) { dragging = true; line.classList.add("drag"); seek(under(e)); }
  hint(e, dot);
};
line.onpointermove = (e) => {
  if (!data) return;
  if (press?.dot && Math.abs(e.clientX - press.x) > 4) { press.dot = null; dragging = true; line.classList.add("drag"); }
  if (dragging) seek(under(e));
  hint(e, press ? press.dot : e.target.closest(".dot"));
};
line.onpointerup = line.onpointercancel = (e) => {
  if (e.type === "pointerup") press?.dot?.play();
  press = null; dragging = false; line.classList.remove("drag"); tip.hidden = true;
};
line.onpointerleave = () => { if (!press) tip.hidden = true; };
document.addEventListener("keydown", (e) => {
  if ($("#recipe").hidden || !$("#cooking").hidden || e.metaKey || e.ctrlKey || e.altKey) return;
  const on = e.target, control = on.closest?.("button, a, input");
  if (e.key === " " && !control) { e.preventDefault(); want(!wanted); }
  if (on.getAttribute?.("role") === "tab") return;
  if (e.key === "ArrowLeft") { e.preventDefault(); seek(v.currentTime - 10); }
  if (e.key === "ArrowRight") { e.preventDefault(); seek(v.currentTime + 10); }
});
// links to her video last an hour; a long cook gets fresh ones
v.onerror = async () => {
  if (!data) return;
  const id = data.job, t = v.currentTime || picked?.t || 0;
  try {
    if (v.dataset.retried) throw new Error();
    v.dataset.retried = 1;
    const fresh = await api("recipe/" + id);
    if (data.job === id) { data = { ...data, video: fresh.video, photos: fresh.photos }; load(data.video, t); }
  } catch {
    if (data.job !== id) return;
    want(false); $("#spin").hidden = true;
    $("#said").className = "said en"; $("#said").textContent = "The video did not load. Refresh the page.";
  }
};
v.onplaying = () => delete v.dataset.retried;

// ---------- cooking: one step at a time, hands full ----------
let n = 0, lock;
const awake = async () => { try { lock = await navigator.wakeLock?.request("screen"); } catch { /* the phone said no, carry on */ } };
function turn(to) {
  if (to >= steps.length) return history.back();
  n = Math.max(0, to);
  const s = steps[n], src = data.photos[(s.done_when?.evidence[0] || s.evidence[0])?.photo], img = $("#cookPhoto");
  $("#cookPlace").textContent = `Step ${n + 1} of ${steps.length}`;
  $("#cookText").textContent = s.text;
  $("#cookMore").replaceChildren(...readyWhen(s));
  img.hidden = !src; if (src) img.src = src;
  $(".cookBody").classList.toggle("bare", !src);
  $(".cookBody").scrollTop = 0;
  $("#cookBack").disabled = n === 0;
  $("#cookNext").textContent = n === steps.length - 1 ? "Done" : "Next step";
}
function cooking(on) {
  $("#cooking").hidden = !on; $("#recipe").inert = on;
  if (on) { want(false); turn(0); awake(); $("#cookNext").focus(); } else { lock?.release(); lock = null; $("#cook").focus({ preventScroll: true }); }
}
// Cooking is one step in the browser's history, so Back closes it and keeps the recipe open.
$("#cook").onclick = () => { history.pushState({ cook: 1 }, ""); cooking(true); };
$("#cookClose").onclick = () => history.back();
addEventListener("popstate", () => { if (!$("#cooking").hidden) cooking(false); });
$("#cookNext").onclick = () => turn(n + 1); $("#cookBack").onclick = () => turn(n - 1);
document.addEventListener("keydown", (e) => { if ($("#cooking").hidden) return; if (e.key === "ArrowRight") turn(n + 1); if (e.key === "ArrowLeft") turn(n - 1); if (e.key === "Escape") history.back(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("#cooking").hidden) awake(); });

// ---------- which page: the link is /#recipe-id ----------
let visit = 0;
async function open() {
  const id = location.hash.slice(1), mine = ++visit;
  want(false); $("#cooking").hidden = true; $("#recipe").inert = false;
  if (!id) return home();
  const slow = setTimeout(opening, 200);
  for (let misses = 0; mine === visit; ) {
    try {
      const d = await api("recipe/" + id);
      clearTimeout(slow);
      if (mine !== visit) return;
      if (d.stage === "done") return recipe(d);
      waiting(d.stage, d.why); misses = 0;
      if (d.stage === "failed") return;
    } catch (x) {
      clearTimeout(slow);
      if (mine !== visit) return;
      if (x.status === 404 || ++misses > 4) { await home(); $("#homeErr").textContent = x.message; return; }
    }
    await new Promise((ok) => setTimeout(ok, 3000));
  }
}
addEventListener("hashchange", open);
const early = location.hash.length > 1 ? setTimeout(opening, 200) : show("home");
setup = await api("setup").catch(() => ({ failed: true }));
const lost = await backFromSignIn().then(() => "", () => "Sign-in did not finish. Please try again.");
clearTimeout(early);
await open();
if (lost) $("#homeErr").textContent = lost;
