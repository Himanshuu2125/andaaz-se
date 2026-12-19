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
const show = (id) => ["home", "wait", "recipe"].forEach((x) => ($("#" + x).hidden = x !== id));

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
  show("wait");
  const at = STAGES.findIndex(([k]) => k === stage), failed = stage === "failed";
  $("#waitTitle").textContent = failed ? "We could not read this video" : "Reading her video";
  $("#waitLead").textContent = failed ? why || "Our AI helpers may be busy or out of free use for today. Please try again later." : "This takes about 5 to 15 minutes. You can close this page and open the same link later.";
  $("#again").hidden = !failed;
  $("#stages").replaceChildren(...(failed ? [] : STAGES.map(([, text], n) => el("li", n < at ? "done" : n === at ? "now" : "", text))));
}

// ---------- the recipe ----------
const SOURCE = { said: "She said it", seen: "She showed it", caption: "On screen" };
const v = $("#v");
let data, steps = [];

function at(t, small, text, play = true) {
  v.currentTime = t;
  if (play) v.play().catch(() => {});
  $("#said").className = hindi(text) ? "said" : "said en";
  $("#said").replaceChildren(el("small", "", `${small}, ${clock(t)}`), text);
  document.querySelectorAll("[data-t]").forEach((e) => e.classList.toggle("on", e.dataset.t === String(t)));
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
    el("span", "hi", said || i.name_hi), e && el("span", ask ? "pill q" : "pill", `${from}, ${e.time}`));
  return e ? jump(row, e, from, e.kind === "said" ? e.quote : `${i.name}, ${i.amount}`) : row;
}
function readyWhen(s) {
  const said = quote(s.done_when?.evidence || []);
  return [s.done_when && el("div", "look", "", el("strong", "", `Ready when: ${s.done_when.text}`), said && el("span", "hi", `“${said}”`)),
    s.safety && el("p", "safe", `Safety tip, not from her video: ${s.safety}`)].filter(Boolean);
}
function step(s) {
  const e = s.evidence[0];
  return el("div", "step", "", el("span", "", String(s.n)), el("div", "", "", el("p", "", s.text), ...readyWhen(s),
    e && jump(el("button", "pill", e.time), e, "This step", s.text)));
}
function doubt(d) {
  const e = d.evidence[0], said = quote(d.evidence), img = e && data.photos[e.photo] && el("img");
  if (img) { img.src = data.photos[e.photo]; img.alt = ""; img.loading = "lazy"; }
  const name = d.about[0].toUpperCase() + d.about.slice(1);
  return el("article", img ? "doubt" : "doubt bare", "", img,
    el("div", "why", "", el("h3", "", name), said && el("span", "hi", said), el("p", "", d.why), e && jump(el("button", "pill", e.time), e, "Not clear", said || name)),
    el("div", "ques", "", el("small", "", "Just ask her"), el("div", "hi", d.question_hi), el("em", "", d.question_en)));
}

function recipe(d) {
  data = d; steps = d.recipe.steps;
  const r = d.recipe;
  show("recipe");
  document.title = `${r.title.text}, Andaaz Se`;
  $("#title").textContent = r.title.text;
  $("#count").textContent = r.ask_dadi.length;
  $("#ingredients").replaceChildren(...r.ingredients.map(ingredient));
  $("#steps").replaceChildren(...steps.map(step), ...(r.notes.length ? [el("p", "tail", "Good to know")] : []), ...r.notes.map((n) => el("p", "note", n.text)));
  $("#ask").replaceChildren(...(r.ask_dadi.length ? [el("p", "note", "She never made these clear, so we don’t pretend to know. Ask her when you’re with her."), ...r.ask_dadi.map(doubt)] : [el("p", "note", "Nothing left to ask. She made it all clear.")]));
  const tabs = [...document.querySelectorAll("[data-tab]")];
  const open = (name) => tabs.forEach((t) => { const on = t.dataset.tab === name; t.setAttribute("aria-selected", on); $("#" + t.dataset.tab).hidden = !on; });
  tabs.forEach((t) => (t.onclick = () => open(t.dataset.tab)));
  open("ingredients");

  v.src = d.video;
  const dots = [...r.ingredients.filter((i) => i.evidence[0]).map((i) => [i.evidence.find((x) => x.kind === i.source) || i.evidence[0], i.source === "unknown", i.name]), ...r.ask_dadi.filter((q) => q.kind !== "vessel" && q.evidence[0]).map((q) => [q.evidence[0], true, q.about])];
  $("#line").querySelectorAll(".dot").forEach((x) => x.remove());
  dots.forEach(([e, ask, name]) => {
    const b = jump(el("button", ask ? "dot q" : "dot"), e, ask ? "Not clear" : SOURCE[e.kind], e.quote || name);
    b.style.left = `${(e.t / d.length) * 100}%`; b.setAttribute("aria-label", `${name}, ${e.time}`);
    $("#line").append(b);
  });
  const first = r.ingredients.find((i) => i.evidence[0] && i.source === "said");
  v.onloadedmetadata = () => { v.onloadedmetadata = null; first && at(first.evidence[0].t, SOURCE[first.evidence[0].kind], quote(first.evidence), false); };
}
v.ontimeupdate = () => { if (data) { $("#fill").style.width = `${(v.currentTime / data.length) * 100}%`; $("#clock").textContent = `${clock(v.currentTime)} / ${clock(data.length)}`; } };
v.onplay = v.onpause = () => { $("#play").classList.toggle("on", !v.paused); $("#play").setAttribute("aria-label", v.paused ? "Play" : "Pause"); };
$("#play").onclick = v.onclick = () => (v.paused ? v.play() : v.pause());
$("#line").onclick = (e) => { if (e.target.classList.contains("dot")) return; const b = $("#line").getBoundingClientRect(); v.currentTime = ((e.clientX - b.left) / b.width) * data.length; };
// links to her video last an hour; a long cook gets fresh ones
v.onerror = async () => { if (!data || v.dataset.retried) return; v.dataset.retried = 1; const t = v.currentTime; data = { ...(await api("recipe/" + data.job)) }; v.src = data.video; v.currentTime = t; };
v.onplaying = () => delete v.dataset.retried;

// ---------- cooking: one step at a time, hands full ----------
let n = 0, lock;
const awake = async () => { try { lock = await navigator.wakeLock?.request("screen"); } catch { /* the phone said no, carry on */ } };
function turn(to) {
  if (to >= steps.length) return cooking(false);
  n = Math.max(0, to);
  const s = steps[n], src = data.photos[(s.done_when?.evidence[0] || s.evidence[0])?.photo], img = $("#cookPhoto");
  $("#cookPlace").textContent = `Step ${n + 1} of ${steps.length}`;
  $("#cookText").textContent = s.text;
  $("#cookMore").replaceChildren(...readyWhen(s));
  img.hidden = !src; if (src) img.src = src;
  $(".cookBody").classList.toggle("bare", !src);
  $("#cookBack").disabled = n === 0;
  $("#cookNext").textContent = n === steps.length - 1 ? "Done" : "Next step";
}
function cooking(on) {
  $("#cooking").hidden = !on; $("#recipe").inert = on;
  if (on) { v.pause(); turn(0); awake(); $("#cookNext").focus(); } else { lock?.release(); lock = null; $("#cook").focus(); }
}
$("#cook").onclick = () => cooking(true); $("#cookClose").onclick = () => cooking(false);
$("#cookNext").onclick = () => turn(n + 1); $("#cookBack").onclick = () => turn(n - 1);
document.addEventListener("keydown", (e) => { if ($("#cooking").hidden) return; if (e.key === "ArrowRight") turn(n + 1); if (e.key === "ArrowLeft") turn(n - 1); if (e.key === "Escape") cooking(false); });
document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("#cooking").hidden) awake(); });

// ---------- which page: the link is /#recipe-id ----------
let visit = 0;
async function open() {
  const id = location.hash.slice(1), mine = ++visit;
  v.pause(); $("#cooking").hidden = true; $("#recipe").inert = false;
  if (!id) return home();
  for (let misses = 0; mine === visit; ) {
    try {
      const d = await api("recipe/" + id);
      if (mine !== visit) return;
      if (d.stage === "done") return recipe(d);
      waiting(d.stage, d.why); misses = 0;
      if (d.stage === "failed") return;
    } catch (x) {
      if (x.status === 404 || ++misses > 4) { await home(); $("#homeErr").textContent = x.message; return; }
    }
    await new Promise((ok) => setTimeout(ok, 3000));
  }
}
addEventListener("hashchange", open);
setup = await api("setup").catch(() => ({}));
const lost = await backFromSignIn().then(() => "", () => "Sign-in did not finish. Please try again.");
await open();
if (lost) $("#homeErr").textContent = lost;
