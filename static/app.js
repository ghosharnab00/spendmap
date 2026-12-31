const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const inr = (n, d = 0) => "₹" + Number(n).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
const short = (n) => (n >= 100000 ? (n / 100000).toFixed(1) + "L" : n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + "k" : String(Math.round(n)));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const mlabel = (m) => (m === "all" ? "All time" : `${MONTHS[+m.slice(5) - 1]} ${m.slice(0, 4)}`);

let S = null, view = "overview", month = null, version = -1, scope = "all";
let F = { q: "", bank: "", cat: "", dir: "", remember: true };
let seen = null, fresh = new Set();

async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-SpendMap": "1" }, body: JSON.stringify(body || {}) });
  return r.json();
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (t.hidden = true), 4500);
}

async function load() {
  const s = await (await fetch("/api/state")).json();
  const ids = new Set(s.transactions.map((t) => t.id));
  if (seen) {
    const added = s.transactions.filter((t) => !seen.has(t.id));
    added.forEach((t) => fresh.add(t.id));
    if (added.length) {
      const t = added[0];
      toast(`New: ${t.direction === "debit" ? "-" : "+"}${inr(t.amount, 2)} ${t.merchant} (${t.bank})`);
      setTimeout(() => { fresh.clear(); render(); }, 8000);
    }
  }
  seen = ids;
  S = s; version = s.version;
  if (!month) month = latestMonth() || new Date().toISOString().slice(0, 7);
  render();
}

async function poll() {
  try {
    const v = await (await fetch("/api/version")).json();
    if (v.version !== version) await load();
    updateLive(true);
  } catch { updateLive(false); }
}

function updateLive(ok) {
  const el = $("#live");
  el.className = "live " + (ok ? "ok" : "bad");
  let txt = ok ? "Live" : "Server offline";
  if (ok && S) {
    const r = S.refresh || {}, li = S.status.last_ingest;
    if (r.running) txt = "Syncing your messages…";
    else if (r.last_end && r.last_ok) txt = `Synced ${ago(r.last_end)}`;
    else if (r.last_end && !r.last_ok) txt = "Sync failed. Tap Sync";
    else txt = li ? `Live. Last update ${ago(li)}` : "Live";
  }
  $("#live-text").textContent = txt;
}
function ago(iso) {
  const sec = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (sec < 60) return "just now";
  if (sec < 3600) return Math.floor(sec / 60) + " min ago";
  if (sec < 86400) return Math.floor(sec / 3600) + " h ago";
  return Math.floor(sec / 86400) + " d ago";
}

/* ---------- data helpers ---------- */
const latestMonth = () => (S.transactions.length ? S.transactions[0].date.slice(0, 7) : null);
const allMonths = () => [...new Set(S.transactions.map((t) => t.date.slice(0, 7)))].sort();
const inMonth = (t, m) => m === "all" || t.date.startsWith(m);
const catColor = (name) => (S.settings.categories.find((c) => c.name === name) || {}).color || "#999";
function signed(t) {
  if (t.kind === "income") return t.direction === "credit" ? t.amount : -t.amount;
  if (t.kind === "spend" || t.kind === "invest") return t.direction === "debit" ? t.amount : -t.amount;
  return 0;
}
function totals(m) {
  const r = { spend: 0, income: 0, invest: 0 };
  S.transactions.filter((t) => inMonth(t, m)).forEach((t) => { if (r[t.kind] !== undefined) r[t.kind] += signed(t); });
  return r;
}
function groupSum(list, keyFn) {
  const g = {};
  list.forEach((t) => { const k = keyFn(t); g[k] = (g[k] || 0) + signed(t); });
  return Object.entries(g).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
}
const shiftMonth = (m, d) => { const [y, mo] = m.split("-").map(Number); const x = new Date(y, mo - 1 + d, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}`; };

/* ---------- views ---------- */
function render() {
  if (!S) return;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.v === view));
  const rb = $("#rv-badge");
  rb.hidden = !S.review.length; rb.textContent = S.review.length;
  updateLive(true);
  const app = $("#app");
  app.innerHTML = ({ overview: vOverview, tx: vTx, ask: vAsk, review: vReview, rules: vRules, setup: vSetup }[view])();
  if (view === "setup") bindSetup();
  if (view === "rules") bindRules();
  if (view === "tx") bindTx();
  if (view === "review") bindReview();
  if (view === "overview") bindOverview();
  if (view === "ask") bindAsk();
}

function monthBar() {
  return `<div class="pagehead"><div class="monthnav"><button data-mv="-1" aria-label="Previous month">‹</button><div class="m">${mlabel(month)}</div><button data-mv="1" aria-label="Next month">›</button></div>
    <button class="btn small" data-mv="all">All time</button></div>`;
}
function bindMonthBar() {
  document.querySelectorAll("[data-mv]").forEach((b) => (b.onclick = () => {
    const v = b.dataset.mv;
    month = v === "all" ? "all" : shiftMonth(month === "all" ? latestMonth() : month, +v);
    render();
  }));
}

function vOverviewOld() {
  if (!S.transactions.length) {
    return `<div class="card empty"><h3 style="color:var(--ink)">No transactions yet</h3>
      <p>Open <b>Setup</b> to connect your iPhone SMS feed, or paste a few bank SMS to try it now.</p>
      <button class="btn primary" onclick="view='setup';render()">Go to Setup</button></div>`;
  }
  const tot = totals(month);
  const prev = month !== "all" ? totals(shiftMonth(month, -1)) : null;
  const left = tot.income - tot.spend - tot.invest;
  const list = S.transactions.filter((t) => inMonth(t, month));
  const cats = groupSum(list.filter((t) => t.kind === "spend"), (t) => t.category);
  const maxc = cats.length ? cats[0][1] : 1;
  const merch = groupSum(list.filter((t) => t.kind === "spend"), (t) => t.merchant).slice(0, 8);
  const delta = prev && prev.spend ? Math.round(((tot.spend - prev.spend) / prev.spend) * 100) : null;
  return `${monthBar()}
  <div class="grid kpis">
    <div class="card kpi"><h2>Spent</h2><div class="v">${inr(tot.spend)}</div><div class="s">${delta === null ? "" : (delta >= 0 ? "+" : "") + delta + "% vs last month"}</div></div>
    <div class="card kpi"><h2>Money in</h2><div class="v in">${inr(tot.income)}</div><div class="s">salary, interest, refunds</div></div>
    <div class="card kpi"><h2>Invested</h2><div class="v">${inr(tot.invest)}</div><div class="s">SIPs and funds</div></div>
    <div class="card kpi"><h2>Left over</h2><div class="v">${inr(left)}</div><div class="s">in, minus spent and invested</div></div>
  </div>
  <div class="grid two">
    <div class="card"><h2>Where the money went</h2>${cats.length ? cats.map(([n, v]) => `
      <div class="bar-row" data-cat="${esc(n)}"><div class="name">${esc(n)}</div>
      <div class="track"><div class="fill" style="width:${(v / maxc) * 100}%;background:${catColor(n)}"></div></div>
      <div class="amt">${inr(v)}<span class="pct">${Math.round((v / tot.spend) * 100)}%</span></div></div>`).join("") : `<div class="mut">No spending this period.</div>`}</div>
    <div class="card"><h2>Balances (from latest SMS)</h2>${balances()}<h2 style="margin-top:18px">Top merchants</h2>
      ${merch.map(([n, v]) => `<div class="row small" style="justify-content:space-between;margin:3px 0"><span>${esc(n)}</span><span>${inr(v)}</span></div>`).join("") || '<div class="mut">None yet.</div>'}</div>
  </div>
  <div class="grid two even">
    <div class="card"><h2>Last 6 months</h2>${trend()}</div>
    <div class="card"><h2>Daily spend</h2>${month === "all" ? '<div class="mut">Pick a month to see the calendar.</div>' : heat()}</div>
  </div>
  <div class="card"><h2>Latest activity</h2><ul class="feed">${S.transactions.slice(0, 8).map((t) => `
    <li><span>${esc(t.merchant)} <span class="tag">${esc(t.category)}</span> <span class="mut small">${t.date}</span></span>
    <span class="${t.direction === "credit" ? "in" : ""}">${t.direction === "credit" ? "+" : "-"}${inr(t.amount, 2)}</span></li>`).join("")}</ul></div>`;
}
function bindOverviewOld() {
  bindMonthBar();
  document.querySelectorAll(".bar-row").forEach((r) => (r.onclick = () => { F.cat = r.dataset.cat; view = "tx"; render(); }));
}

function balances() {
  const seenK = {}, out = [];
  S.transactions.forEach((t) => {
    const k = t.bank + (t.account || "");
    if (t.balance != null && !seenK[k]) { seenK[k] = 1; out.push(t); }
  });
  if (!out.length) return '<div class="mut small">Balances appear when your SMS include "Avl Bal".</div>';
  return out.map((t) => `<div class="row" style="justify-content:space-between;margin:3px 0"><span>${t.bank}${t.account ? " ····" + t.account : ""}
    <span class="mut small">${t.date}</span></span><b>${inr(t.balance, 2)}</b></div>`).join("");
}

function trend() {
  const base = month === "all" ? latestMonth() : month;
  const ms = [-5, -4, -3, -2, -1, 0].map((d) => shiftMonth(base, d));
  const data = ms.map((m) => ({ m, ...totals(m) }));
  const max = Math.max(1, ...data.flatMap((d) => [d.spend, d.income, d.invest]));
  const W = 520, H = 190, pad = 22, bw = 13, gw = (W - 20) / 6;
  let g = "";
  data.forEach((d, i) => {
    const x0 = 10 + i * gw + (gw - bw * 3 - 4) / 2;
    [["income", "var(--in)"], ["spend", "#c58a3d"], ["invest", "var(--accent)"]].forEach(([k, col], j) => {
      const h = (d[k] / max) * (H - pad - 14);
      g += `<rect x="${x0 + j * (bw + 2)}" y="${H - pad - h}" width="${bw}" height="${Math.max(h, 0)}" rx="3" fill="${col}"><title>${mlabel(d.m)} ${k}: ${inr(d[k])}</title></rect>`;
    });
    g += `<text x="${10 + i * gw + gw / 2}" y="${H - 6}" text-anchor="middle">${MONTHS[+d.m.slice(5) - 1]}</text>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Monthly money in, spent and invested">${g}</svg>
    <div class="small mut"><span class="in">■</span> in &nbsp;<span style="color:#c58a3d">■</span> spent &nbsp;<span style="color:var(--accent)">■</span> invested</div>`;
}

function heat() {
  const [y, mo] = month.split("-").map(Number);
  const days = new Date(y, mo, 0).getDate();
  const first = (new Date(y, mo - 1, 1).getDay() + 6) % 7;
  const per = {};
  S.transactions.filter((t) => t.date.startsWith(month) && t.kind === "spend").forEach((t) => { per[+t.date.slice(8)] = (per[+t.date.slice(8)] || 0) + signed(t); });
  const max = Math.max(1, ...Object.values(per));
  let h = ["M", "T", "W", "T", "F", "S", "S"].map((d) => `<div class="dow">${d}</div>`).join("");
  for (let i = 0; i < first; i++) h += `<div style="background:transparent"></div>`;
  for (let d = 1; d <= days; d++) {
    const v = Math.max(per[d] || 0, 0), p = Math.round((v / max) * 85);
    h += `<div class="${p > 50 ? "h" : ""}" title="${d} ${mlabel(month)}: ${inr(v)}" style="${v ? `background:color-mix(in srgb, var(--accent) ${Math.max(p, 12)}%, var(--line))` : ""}">${d}${v ? `<br>${short(v)}` : ""}</div>`;
  }
  return `<div class="heat">${h}</div>`;
}

function vTxTable() {
  const cats = S.settings.categories;
  let list = S.transactions.filter((t) => inMonth(t, month));
  if (F.bank) list = list.filter((t) => t.bank === F.bank);
  if (F.cat) list = list.filter((t) => t.category === F.cat);
  if (F.dir) list = list.filter((t) => t.direction === F.dir);
  if (F.q) { const q = F.q.toLowerCase(); list = list.filter((t) => (t.merchant + " " + t.raw + " " + t.category).toLowerCase().includes(q)); }
  const opts = (sel) => cats.map((c) => `<option ${c.name === sel ? "selected" : ""}>${esc(c.name)}</option>`).join("");
  return `${monthBar()}
  <div class="filters">
    <input type="search" id="f-q" placeholder="Search merchant or message" value="${esc(F.q)}">
    <select id="f-bank"><option value="">All banks</option><option ${F.bank === "DBS" ? "selected" : ""}>DBS</option><option ${F.bank === "PNB" ? "selected" : ""}>PNB</option></select>
    <select id="f-cat"><option value="">All categories</option>${opts(F.cat)}</select>
    <select id="f-dir"><option value="">In and out</option><option value="debit" ${F.dir === "debit" ? "selected" : ""}>Out</option><option value="credit" ${F.dir === "credit" ? "selected" : ""}>In</option></select>
    <label class="small"><input type="checkbox" id="f-rem" ${F.remember ? "checked" : ""}> Remember category for this merchant</label>
  </div>
  <div class="card" style="padding:6px 10px;overflow-x:auto"><table>
    <tr><th>Date</th><th>Merchant</th><th>Account</th><th>Category</th><th class="n">Amount</th><th></th></tr>
    ${list.slice(0, 400).map((t) => `<tr class="${fresh.has(t.id) ? "fresh" : ""}"><td class="small">${t.date}</td>
      <td title="${esc(t.raw)}">${esc(t.merchant)}</td><td><span class="tag">${t.bank}${t.account ? " " + t.account : ""}</span></td>
      <td><select data-id="${t.id}" class="cat-sel">${opts(t.category)}</select></td>
      <td class="n ${t.direction === "credit" ? "in" : ""}">${t.direction === "credit" ? "+" : "-"}${inr(t.amount, 2)}</td>
      <td><button class="btn small" data-del="${t.id}" title="Remove this transaction">✕</button></td></tr>`).join("") ||
      `<tr><td colspan="6" class="empty">Nothing matches.</td></tr>`}
  </table>${list.length > 400 ? `<div class="mut small" style="padding:8px">Showing 400 of ${list.length}. Narrow the filters.</div>` : ""}</div>`;
}
function bindTx() {
  bindMonthBar();
  const upd = () => render();
  $("#f-q").oninput = (e) => { F.q = e.target.value; const pos = e.target.selectionStart; render(); const el = $("#f-q"); el.focus(); el.setSelectionRange(pos, pos); };
  $("#f-bank").onchange = (e) => { F.bank = e.target.value; upd(); };
  $("#f-cat").onchange = (e) => { F.cat = e.target.value; upd(); };
  $("#f-dir").onchange = (e) => { F.dir = e.target.value; upd(); };
  $("#f-rem").onchange = (e) => { F.remember = e.target.checked; };
  document.querySelectorAll(".cat-sel").forEach((s) => (s.onchange = async () => {
    await post("/api/tx/category", { id: s.dataset.id, category: s.value, remember: F.remember });
    await load();
    toast("Category saved" + (F.remember ? " and remembered for this merchant" : ""));
  }));
  document.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
    if (confirm("Remove this transaction from Spend Map? (Your bank record is not affected.)")) { await post("/api/tx/delete", { id: b.dataset.del }); load(); }
  }));
}

function vReview() {
  if (!S.review.length) return `<div class="card empty">Nothing to review. Messages the parser could not read will show up here instead of being lost.</div>`;
  return S.review.map((r) => `<div class="card" style="margin-bottom:12px" data-rid="${r.id}">
    <div class="small mut">${esc(r.bank)} · ${esc(r.reason)}</div><pre>${esc(r.raw)}</pre>
    <div class="row"><input type="date" class="r-date" value="${(r.received || new Date().toISOString()).slice(0, 10)}">
    <input class="r-amt" type="number" step="0.01" placeholder="Amount">
    <select class="r-dir"><option value="debit">Out</option><option value="credit">In</option></select>
    <input class="r-mer" placeholder="Merchant or person">
    <button class="btn primary r-add">Add</button><button class="btn r-skip">Dismiss</button></div></div>`).join("");
}
function bindReview() {
  document.querySelectorAll("[data-rid]").forEach((c) => {
    const r = S.review.find((x) => x.id === c.dataset.rid);
    c.querySelector(".r-add").onclick = async () => {
      const res = await post("/api/tx/add", { date: c.querySelector(".r-date").value, amount: c.querySelector(".r-amt").value,
        direction: c.querySelector(".r-dir").value, merchant: c.querySelector(".r-mer").value, bank: r.bank, raw: r.raw, review_id: r.id });
      if (res.error) toast(res.error); else load();
    };
    c.querySelector(".r-skip").onclick = async () => { await post("/api/review/dismiss", { id: r.id }); load(); };
  });
}

function vRules() {
  const s = S.settings;
  const opts = s.categories.map((c) => `<option>${esc(c.name)}</option>`).join("");
  const mine = s.rules.map((r, i) => ({ ...r, i })).filter((r) => !r.builtin);
  const built = s.rules.map((r, i) => ({ ...r, i })).filter((r) => r.builtin);
  const row = (r) => `<tr><td><code>${esc(r.pattern.length > 80 ? r.pattern.slice(0, 80) + "…" : r.pattern)}</code></td><td>${esc(r.category)}</td>
    <td><button class="btn small" data-rdel="${r.i}">Delete</button></td></tr>`;
  return `<div class="card" style="margin-bottom:14px"><h2>Add a rule</h2>
    <div class="small mut">If the merchant or SMS text contains the words below (use | for "or"), put it in this category. Newest rules win.</div>
    <div class="row"><input id="r-pat" placeholder="e.g. rahul sharma|mom" style="min-width:240px"><select id="r-cat">${opts}</select><button class="btn primary" id="r-add">Add rule</button></div></div>
  <div class="card" style="margin-bottom:14px"><h2>Add a category</h2>
    <div class="row"><input id="c-name" placeholder="e.g. Pets"><select id="c-kind"><option value="spend">Spending</option><option value="invest">Investing</option><option value="income">Money in</option><option value="transfer">Ignore (transfer)</option></select>
    <input type="color" id="c-col" value="#6d8fb0"><button class="btn" id="c-add">Add category</button></div></div>
  <div class="card" style="margin-bottom:14px"><h2>Your rules (${mine.length})</h2><table>${mine.map(row).join("") || '<tr><td class="mut">None yet. Changing a category on the Transactions tab creates one.</td></tr>'}</table></div>
  <div class="card"><h2>Built-in rules</h2><table>${built.map(row).join("")}</table></div>`;
}
function bindRules() {
  $("#r-add").onclick = async () => { const p = $("#r-pat").value.trim(); if (!p) return; await post("/api/settings", { add_rule: { pattern: p, category: $("#r-cat").value } }); load(); };
  $("#c-add").onclick = async () => { const n = $("#c-name").value.trim(); if (!n) return; await post("/api/settings", { add_category: { name: n, kind: $("#c-kind").value, color: $("#c-col").value } }); load(); };
  document.querySelectorAll("[data-rdel]").forEach((b) => (b.onclick = async () => { await post("/api/settings", { delete_rule: +b.dataset.rdel }); load(); }));
}

function backupBody() {
  const b = S.backup || {}, off = (S.settings.offsite_backup_dir || "");
  const when = b.last_copy ? new Date(b.last_copy).toLocaleString() : "not yet";
  const warn = !off ? `<p class="warn-t"><b>No second copy yet.</b> Your data exists in one folder only. Type a folder below (iCloud Drive or an external drive) so it survives a lost or broken Mac.</p>` : "";
  return `${b.recovered ? `<p class="warn-t"><b>Recovered automatically:</b> ${esc(b.recovered)}</p>` : ""}
    ${b.error ? `<p class="warn-t">${esc(b.error)}</p>` : ""}${warn}
    <p class="small"><b>Main copy:</b> <code>${esc(b.data_dir || "")}</code> (plus hourly, daily and monthly snapshots next to it)</p>
    <p class="small"><b>Second copy:</b> ${off ? `<code>${esc(off)}</code>, last written <b>${esc(when)}</b>. Updated on every change; keeps 30 daily copies and one per month forever.` : "off"}</p>
    <div class="row"><input id="bk-dir" placeholder="Folder for the second copy" value="${esc(off)}" style="flex:1;min-width:220px">
      <button class="btn" id="bk-save">Save folder</button><button class="btn primary" id="bk-now">Back up now</button></div>
    <p class="small mut">If the main file is ever damaged or deleted, Spend Map restores the newest good copy by itself when it starts.
      <a href="/api/export.json">Download a backup file</a></p>`;
}

function vSetup() {
  const st = S.status;
  const dir = (S.inbox_path || "").replace(/\/[^/]*$/, "");
  return `<div class="grid two even">
  <div class="card"><h2>Live feed status</h2>
    <p><b>iPhone Shortcut feed:</b> <span class="${st.inbox.startsWith("watching") ? "ok-t" : "warn-t"}">${esc(st.inbox)}</span></p>
    <p><b>Mac Messages feed:</b> <span class="${st.messages === "watching" ? "ok-t" : "mut"}">${esc(st.messages)}</span></p>
    <label class="small"><input type="checkbox" id="msg-on" ${S.settings.messages_enabled ? "checked" : ""}> Also read bank SMS from the Mac's Messages app (needs Full Disk Access, see below)</label>
    <p class="small mut">Inbox file: <code>${esc(S.inbox_path)}</code></p>
    <p><a class="btn" href="/api/export.csv">Export all as CSV</a></p></div>
  <div class="card"><h2>Try it now: paste SMS</h2>
    <textarea id="paste" placeholder="Paste one or more bank SMS. Separate messages with a blank line."></textarea>
    <div class="row"><button class="btn primary" id="paste-go">Add to Spend Map</button><span id="paste-res" class="small mut"></span></div></div></div>
  <div class="card" style="margin-top:14px"><h2>Your data is backed up</h2>
    ${backupBody()}
  </div>
  <div class="card" style="margin-top:14px"><h2>Sync from this Mac</h2>
    <p class="small">If the <b>${esc(S.settings.refresh_shortcut || "SpendMap Backfill")}</b> shortcut has synced to this Mac through iCloud (open the Shortcuts app to check), Spend Map can run it here to pull in new bank messages, with no phone needed. Your Mac must receive your texts (iPhone: Settings, Messages, Text Message Forwarding).</p>
    <label class="small"><input type="checkbox" id="auto-sync" ${S.settings.auto_refresh === true ? "checked" : ""}> Sync automatically when I open Spend Map (at most every 30 minutes)</label>
    <div class="row"><button class="btn" id="sync-setup">Sync now</button><span class="small mut">${(S.refresh && S.refresh.message) ? esc(S.refresh.message) : ""}</span></div>
    <p class="small mut">Tip: set the shortcut's date window to the last 14 days so a sync takes seconds.</p></div>
  <div class="card" style="margin-top:14px"><h2>Connect your iPhone (real-time, about 10 minutes, once)</h2>
    <p class="small mut">Your iPhone and this Mac must use the same Apple ID so iCloud Drive carries the file. Steps are based on how Shortcuts works in iOS 17 and later. Menu names can differ slightly.</p>
    <ol class="steps">
      <li>Open <b>Shortcuts</b> on your iPhone, go to <b>Automation</b>, tap <b>+</b>, choose <b>Message</b>.</li>
      <li>Set <b>Message Contains</b> to <code>debited</code>. Choose <b>Run Immediately</b>. Turn off <b>Notify When Run</b>.</li>
      <li>Add action <b>If</b>: Message <b>contains</b> <code>PNB</code> (add an <b>Or</b> for <code>DBS</code>). This keeps other banks out of the file.</li>
      <li>Inside the If, add a <b>Text</b> action with these lines, using the Message variables (Sender, Content) and <b>Current Date</b> formatted as ISO 8601:
        <pre>#SMS#
Sender: [Sender]
Date: [Current Date]
[Content]</pre></li>
      <li>Add <b>Append to File</b>, folder <code>iCloud Drive / SpendMap</code>, file <code>sms-inbox.txt</code>. Turn on <b>Make New Line</b>.</li>
      <li>Repeat the automation for <code>credited</code> (and optionally <code>withdrawn</code>). Easiest: duplicate the first one and change the keyword.</li>
    </ol>
    <p class="small mut">Folder on this Mac: <code>${esc(dir)}</code>. It appears in iCloud Drive within a minute of the first run.</p></div>
  <div class="card" style="margin-top:14px"><h2>Optional: read the Mac's Messages app directly</h2>
    <p class="small">If your iPhone forwards texts to this Mac (iPhone: Settings, Messages, Text Message Forwarding), Spend Map can read <b>only messages whose sender ID contains PNB or DBS</b>. macOS blocks this until you allow it:
    System Settings, Privacy and Security, Full Disk Access, add the app that runs the server (Terminal, or Python). Then tick the box above. Everything else in Messages stays unread.</p></div>`;
}
function bindSetup() {
  $("#bk-now").onclick = async () => { const r = await post("/api/backup"); toast(r.backup && r.backup.error ? r.backup.error : "Backed up."); load(); };
  $("#bk-save").onclick = async () => { await post("/api/settings", { offsite_backup_dir: $("#bk-dir").value.trim() }); await post("/api/backup"); toast("Second copy folder saved."); load(); };
  $("#auto-sync").onchange = async (e) => { await post("/api/settings", { auto_refresh: e.target.checked }); load(); };
  $("#sync-setup").onclick = () => syncNow(true);
  $("#msg-on").onchange = async (e) => { await post("/api/settings", { messages_enabled: e.target.checked }); load(); };
  $("#paste-go").onclick = async () => {
    const r = await post("/api/ingest", { text: $("#paste").value, source: "paste" });
    toast(`Added ${r.added}, duplicates ${r.duplicates}, sent to review ${r.review}, ignored ${r.skipped}`);
    if (r.added || r.review) { $("#paste").value = ""; await load(); }
  };
}

document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => { view = b.dataset.v; render(); }));
if (["overview", "tx", "ask", "review", "rules", "setup"].includes(location.hash.slice(1))) view = location.hash.slice(1);
load().catch(() => updateLive(false));
setInterval(poll, 2500);


/* =====================  Accounts-first overview  ===================== */
// An account is "BANK ····last4". A transaction with no account number is given to its bank's only account.
function accountList() {
  const per = {};
  S.transactions.forEach((t) => { if (t.account) per[t.bank + "|" + t.account] = 1; });
  return Object.keys(per).map((k) => { const [bank, last4] = k.split("|"); return { key: k, bank, last4 }; })
    .sort((a, b) => a.bank.localeCompare(b.bank) || a.last4.localeCompare(b.last4));
}
function acctOf(t, list) {
  if (t.account) return t.bank + "|" + t.account;
  const mine = list.filter((a) => a.bank === t.bank);
  return mine.length === 1 ? mine[0].key : null;
}
function scoped(list) {
  const accts = accountList();
  if (scope === "all") return S.transactions;
  return S.transactions.filter((t) => acctOf(t, accts) === scope);
}
function latestBalance(key, accts) {
  const t = S.transactions.find((x) => x.balance != null && acctOf(x, accts) === key);
  return t ? { bal: t.balance, date: t.date } : null;
}
function monthsOf(list) { return [...new Set(list.map((t) => t.date.slice(0, 7)))].sort(); }
function sumKind(list, m) {
  const r = { spend: 0, income: 0, invest: 0 };
  list.filter((t) => t.date.startsWith(m)).forEach((t) => { if (r[t.kind] !== undefined) r[t.kind] += signed(t); });
  return r;
}

function vOverviewV1() {
  if (!S.transactions.length) return vOverviewOld();
  const accts = accountList();
  if (scope !== "all" && !accts.find((a) => a.key === scope)) scope = "all";
  const list = scoped();
  const months = monthsOf(list);
  if (!months.includes(month)) month = months[months.length - 1] || month;
  const cur = new Date().toISOString().slice(0, 7);
  const totalBal = accts.reduce((n, a) => { const b = latestBalance(a.key, accts); return n + (b ? b.bal : 0); }, 0);
  const cards = [`<div class="acct ${scope === "all" ? "on" : ""}" data-scope="all"><div class="a-top">All accounts</div>
      <div class="a-bal">${inr(totalBal)}</div><div class="a-sub">${accts.length} bank account${accts.length === 1 ? "" : "s"}</div></div>`]
    .concat(accts.map((a) => {
      const b = latestBalance(a.key, accts);
      const mt = S.transactions.filter((t) => acctOf(t, accts) === a.key && t.date.startsWith(month));
      const inn = mt.filter((t) => t.kind === "income").reduce((n, t) => n + signed(t), 0);
      const out = mt.filter((t) => t.kind === "spend").reduce((n, t) => n + signed(t), 0);
      return `<div class="acct ${scope === a.key ? "on" : ""}" data-scope="${a.key}"><div class="a-top">${esc(a.bank)} <span class="mut">····${esc(a.last4)}</span></div>
        <div class="a-bal">${b ? inr(b.bal) : "no balance yet"}</div>
        <div class="a-sub">${mlabel(month)}: <span class="in">+${short(inn)}</span> · <span>-${short(out)}</span></div></div>`;
    }));
  const orphan = S.transactions.filter((t) => !acctOf(t, accts)).length;
  const tot = sumKind(list, month);
  const left = tot.income - tot.spend - tot.invest;
  const inMonth_ = list.filter((t) => t.date.startsWith(month));
  const spendCats = groupSum(inMonth_.filter((t) => t.kind === "spend"), (t) => t.category);
  const incCats = groupSum(inMonth_.filter((t) => t.kind === "income"), (t) => t.category);
  const incSrc = groupSum(inMonth_.filter((t) => t.kind === "income"), (t) => t.merchant).slice(0, 6);
  const maxS = spendCats.length ? spendCats[0][1] : 1, maxI = incCats.length ? incCats[0][1] : 1;
  const scopeName = scope === "all" ? "All accounts" : (() => { const a = accts.find((x) => x.key === scope); return `${a.bank} ····${a.last4}`; })();
  const bars = (arr, max, total, color, kindTag) => arr.length ? arr.map(([n, v]) => `
      <div class="bar-row" data-cat="${esc(n)}" ${kindTag ? `data-k="${kindTag}"` : ""}><div class="name">${esc(n)}</div>
      <div class="track"><div class="fill" style="width:${(v / max) * 100}%;background:${color || catColor(n)}"></div></div>
      <div class="amt">${inr(v)}<span class="pct">${total ? Math.round((v / total) * 100) : 0}%</span></div></div>`).join("") : `<div class="mut">Nothing this month.</div>`;
  return `
  <div class="summary"><b>${accts.length}</b> bank account${accts.length === 1 ? "" : "s"} · total balance <b>${inr(totalBal)}</b>
    <span class="mut small"> (from the latest balance in each account's SMS)</span></div>
  <div class="accts">${cards.join("")}</div>
  ${orphan ? `<div class="mut small" style="margin:-4px 0 12px">${orphan} transaction${orphan === 1 ? "" : "s"} could not be tied to one account (shown in "All accounts" only).</div>` : ""}
  ${headlineRow(list, months)}
  <div class="card" style="margin-bottom:14px"><h2>${esc(scopeName)} · month by month</h2>${monthChart(list, months)}</div>
  <div class="month-bar"><button data-mv="-1">‹</button><div class="m">${mlabel(month)}</div><button data-mv="1">›</button>
    ${month === cur ? '<span class="mut small">this month so far</span>' : ""}</div>
  <div class="grid kpis">
    <div class="card kpi"><h2>Income</h2><div class="v in">${inr(tot.income)}</div><div class="s">salary, interest, refunds</div></div>
    <div class="card kpi"><h2>Spent</h2><div class="v">${inr(tot.spend)}</div><div class="s">${tot.income ? Math.round((tot.spend / tot.income) * 100) + "% of income" : ""}</div></div>
    <div class="card kpi"><h2>Invested</h2><div class="v">${inr(tot.invest)}</div><div class="s">SIPs and funds</div></div>
    <div class="card kpi"><h2>Left over</h2><div class="v">${inr(left)}</div><div class="s">income minus spent and invested</div></div>
  </div>
  <div class="card" style="margin-bottom:14px"><h2>Pace · ${mlabel(month)} vs the month before</h2>${paceChart(list, month)}</div>
  <div class="grid two even">
    <div class="card"><h2>Expenditure breakdown · ${mlabel(month)}</h2>${bars(spendCats, maxS, tot.spend, null, "spend")}</div>
    <div class="card"><h2>Income breakdown · ${mlabel(month)}</h2>${bars(incCats, maxI, tot.income, "var(--in)", "income")}
      ${incSrc.length ? `<h2 style="margin-top:16px">Where it came from</h2>${incSrc.map(([n, v]) => `<div class="row small" style="justify-content:space-between;margin:3px 0"><span>${esc(n)}</span><span class="in">${inr(v)}</span></div>`).join("")}` : ""}</div>
  </div>
  <div class="card"><h2>Latest in ${esc(scopeName)}</h2><ul class="feed">${list.slice(0, 8).map((t) => `
    <li><span>${esc(t.merchant)} <span class="tag">${esc(t.category)}</span> <span class="mut small">${t.date}</span></span>
    <span class="${t.direction === "credit" ? "in" : ""}">${t.direction === "credit" ? "+" : "-"}${inr(t.amount, 2)}</span></li>`).join("")}</ul></div>`;
}

function monthChart(list, months) {
  if (!months.length) return '<div class="mut">No data.</div>';
  const last = months.slice(-12);
  const data = last.map((m) => ({ m, ...sumKind(list, m) }));
  const max = Math.max(1, ...data.flatMap((d) => [d.spend, d.income]));
  const W = 760, H = 230, padB = 26, padT = 14, gw = (W - 20) / data.length, bw = Math.min(34, gw * 0.45);
  const y = (v) => H - padB - (v / max) * (H - padB - padT);
  let g = "", pts = [];
  data.forEach((d, i) => {
    const cx = 10 + i * gw + gw / 2;
    const sel = d.m === month;
    g += `<rect data-m="${d.m}" x="${cx - gw / 2 + 2}" y="${padT - 6}" width="${gw - 4}" height="${H - padB - padT + 6}" rx="8" fill="${sel ? "var(--accent-soft)" : "transparent"}" style="cursor:pointer"><title>${mlabel(d.m)}: income ${inr(d.income)}, spent ${inr(d.spend)}</title></rect>`;
    g += `<rect data-m="${d.m}" x="${cx - bw / 2}" y="${y(d.spend)}" width="${bw}" height="${Math.max(H - padB - y(d.spend), 0)}" rx="4" fill="#c58a3d" style="cursor:pointer"><title>${mlabel(d.m)} spent ${inr(d.spend)}</title></rect>`;
    pts.push([cx, y(d.income), d]);
    g += `<text x="${cx}" y="${H - 8}" text-anchor="middle" style="${sel ? "font-weight:700;fill:var(--ink)" : ""}">${MONTHS[+d.m.slice(5) - 1]}${d.m.slice(5) === "01" || data.length < 7 ? " " + d.m.slice(2, 4) : ""}</text>`;
    if (d.spend) g += `<text x="${cx}" y="${y(d.spend) - 4}" text-anchor="middle">${short(d.spend)}</text>`;
  });
  const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
  g += `<path d="${line}" fill="none" stroke="var(--in)" stroke-width="2.5" stroke-linejoin="round"/>`;
  pts.forEach(([cx, cy, d]) => { g += `<circle data-m="${d.m}" cx="${cx}" cy="${cy}" r="4.5" fill="var(--in)" style="cursor:pointer"><title>${mlabel(d.m)} income ${inr(d.income)}</title></circle>`; });
  const rows = data.slice().reverse().map((d) => `<tr data-m="${d.m}" style="cursor:pointer;${d.m === month ? "background:var(--accent-soft)" : ""}">
      <td>${mlabel(d.m)}</td><td class="n in">${inr(d.income)}</td><td class="n">${inr(d.spend)}</td><td class="n">${inr(d.invest)}</td>
      <td class="n ${d.income - d.spend - d.invest < 0 ? "warn-t" : ""}">${inr(d.income - d.spend - d.invest)}</td></tr>`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Income line and spending bars by month">${g}</svg>
    <div class="small mut" style="margin:2px 0 10px"><span class="in">●━</span> income (line) &nbsp; <span style="color:#c58a3d">■</span> spent (bars). Tap a month to see its breakdown.</div>
    <div style="overflow-x:auto"><table><tr><th>Month</th><th class="n">Income</th><th class="n">Spent</th><th class="n">Invested</th><th class="n">Left over</th></tr>${rows}</table></div>`;
}

function bindOverviewV1() {
  if (!S.transactions.length) return bindOverviewOld();
  document.querySelectorAll("[data-scope]").forEach((c) => (c.onclick = () => { scope = c.dataset.scope; render(); }));
  document.querySelectorAll("[data-m]").forEach((c) => (c.onclick = () => { month = c.dataset.m; render(); }));
  document.querySelectorAll(".month-bar [data-mv]").forEach((b) => (b.onclick = () => {
    const ms = monthsOf(scoped()); const i = ms.indexOf(month) + (+b.dataset.mv);
    if (i >= 0 && i < ms.length) { month = ms[i]; render(); }
  }));
  document.querySelectorAll(".bar-row").forEach((r) => (r.onclick = () => { F.cat = r.dataset.cat; view = "tx"; render(); }));
}


/* =====================  Ask  ===================== */
let askLog = [];
function vAsk() {
  const ai = S.settings.ai_mode === "claude", key = S.ai && S.ai.claude_key_found;
  const chips = ["How much did I spend last month?", "What is my income each month?", "Top 5 merchants in December",
    "How much on food in November?", "What are my balances?", "How much did I save in December?", "Average monthly spending"];
  return `<div class="card" style="margin-bottom:14px"><h2>Ask about your money</h2>
    <div class="row"><input id="ask-q" placeholder="e.g. How much did I spend on groceries last month?" style="flex:1;min-width:240px"><button class="btn primary" id="ask-go">Ask</button></div>
    <div class="row">${chips.map((c) => `<button class="btn small chip">${esc(c)}</button>`).join("")}</div>
    <div id="ask-out">${askLog.map((m) => `<div class="card" style="margin-top:10px"><div class="small mut">${esc(m.q)} <span class="tag">${m.mode === "claude" ? "Claude" : "offline"}</span></div><pre style="white-space:pre-wrap;margin:6px 0 0">${esc(m.a)}</pre>${m.w ? `<div class="small warn-t">${esc(m.w)}</div>` : ""}</div>`).join("")}</div></div>
  <div class="card"><h2>How answers are made</h2>
    <p class="small"><b>Offline mode (default):</b> a built-in engine answers common questions from your data on this computer. Nothing is sent anywhere.</p>
    <p class="small"><b>Claude mode (optional):</b> for open-ended questions, Spend Map sends a <i>summary</i> of your data (monthly totals and category totals, plus balances) and your question to the Anthropic API. It needs your own API key set as <code>ANTHROPIC_API_KEY</code> before starting Spend Map. ${key ? '<span class="ok-t">A key was found.</span>' : '<span class="warn-t">No key found, so Claude mode cannot run.</span>'}</p>
    <label class="small"><input type="checkbox" id="ai-on" ${ai ? "checked" : ""} ${key ? "" : "disabled"}> Use Claude for answers (sends the summary above to Anthropic)</label><br>
    <label class="small"><input type="checkbox" id="ai-tx" ${S.settings.ai_send_transactions ? "checked" : ""} ${key ? "" : "disabled"}> Also send my 150 most recent transactions, including payee names</label></div>`;
}
function bindAsk() {
  const go = async (q) => {
    q = (q || $("#ask-q").value).trim(); if (!q) return;
    $("#ask-go").disabled = true; $("#ask-go").textContent = "Thinking...";
    const r = await post("/api/ask", { question: q });
    askLog.unshift({ q, a: r.answer || r.error, mode: r.mode, w: r.warning });
    render();
  };
  $("#ask-go").onclick = () => go();
  const preset = new URLSearchParams(location.search).get("ask");   // /?ask=question#ask pre-asks a question
  if (preset && !askLog.length) { $("#ask-q").value = preset; go(preset); }
  $("#ask-q").onkeydown = (e) => { if (e.key === "Enter") go(); };
  document.querySelectorAll(".chip").forEach((c) => (c.onclick = () => go(c.textContent)));
  $("#ai-on").onchange = async (e) => { await post("/api/settings", { ai_mode: e.target.checked ? "claude" : "offline" }); load(); };
  $("#ai-tx").onchange = async (e) => { await post("/api/settings", { ai_send_transactions: e.target.checked }); load(); };
}


/* ---- headline numbers (all months in scope) ---- */
function headlineRow(list, months) {
  const spend = list.filter((t) => t.kind === "spend" && t.direction === "debit");
  const inc = list.filter((t) => t.kind === "income").reduce((n, t) => n + signed(t), 0);
  const sp = list.filter((t) => t.kind === "spend").reduce((n, t) => n + signed(t), 0);
  const n = Math.max(months.length, 1);
  const avgPay = spend.length ? spend.reduce((a, t) => a + t.amount, 0) / spend.length : 0;
  const box = (h, v, sub, cls) => `<div class="card kpi"><h2>${h}</h2><div class="v ${cls || ""}">${v}</div><div class="s">${sub}</div></div>`;
  return `<div class="grid kpis">${box("Total income", inr(inc), `${months.length} month${months.length === 1 ? "" : "s"} of data`, "in")}
    ${box("Total spent", inr(sp), `${spend.length} payments`)}
    ${box("Average per month", inr(sp / n), `income ${inr(inc / n)} per month`)}
    ${box("Average per payment", inr(avgPay), "across all spending")}</div>`;
}

/* ---- cumulative spend: this month vs the month before ---- */
function paceChart(list, m) {
  const prevM = shiftMonth(m, -1);
  const daysIn = (ym) => new Date(+ym.slice(0, 4), +ym.slice(5), 0).getDate();
  const series = (ym) => {
    const per = new Array(32).fill(0);
    list.filter((t) => t.date.startsWith(ym) && t.kind === "spend").forEach((t) => { per[+t.date.slice(8)] += signed(t); });
    let c = 0; const out = [];
    for (let d = 1; d <= daysIn(ym); d++) { c += per[d]; out.push(c); }
    return out;
  };
  const a = series(m), b = series(prevM);
  const today = new Date().toISOString().slice(0, 7) === m ? new Date().getDate() : a.length;
  const cut = Math.min(today, a.length);
  const max = Math.max(1, ...a, ...b);
  const W = 760, H = 210, pl = 8, pb = 24, pt = 10, days = Math.max(a.length, b.length);
  const x = (d) => pl + (d / (days - 1)) * (W - pl * 2), y = (v) => H - pb - (v / max) * (H - pb - pt);
  const path = (arr, upto) => arr.slice(0, upto).map((v, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1)).join(" ");
  const diff = a[cut - 1] - (b[Math.min(cut, b.length) - 1] || 0);
  const msg = b.some((v) => v) ? `By day ${cut} you have spent <b>${inr(a[cut - 1])}</b>, which is <b class="${diff > 0 ? "warn-t" : "in"}">${inr(Math.abs(diff))} ${diff > 0 ? "more" : "less"}</b> than the same point in ${mlabel(prevM)}.`
    : `By day ${cut} you have spent <b>${inr(a[cut - 1])}</b>. There is no earlier month to compare with yet.`;
  const ticks = [1, 8, 15, 22, days].map((d) => `<text x="${x(d - 1)}" y="${H - 6}" text-anchor="middle">${d}</text>`).join("");
  return `<div class="small" style="margin-bottom:6px">${msg}</div>
  <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Cumulative spending, this month against last month">
    <path d="${path(b, b.length)}" fill="none" stroke="var(--mute)" stroke-width="2" stroke-dasharray="5 5"/>
    <path d="${path(a, cut)}" fill="none" stroke="#c58a3d" stroke-width="3" stroke-linejoin="round"/>
    <circle cx="${x(cut - 1)}" cy="${y(a[cut - 1])}" r="4.5" fill="#c58a3d"/>${ticks}</svg>
  <div class="small mut"><span style="color:#c58a3d">━</span> ${mlabel(m)} &nbsp; <span>┅</span> ${mlabel(prevM)} (dashed)</div>`;
}


/* =====================  v2 Home, built from Copilot / Monarch / Actual patterns  ===================== */
const ICON = { "Food & Dining": "🍜", "Groceries & Quick Commerce": "🛒", "Transport & Fuel": "⛽", "Shopping": "🛍️", "Subscriptions & AI": "✨",
  "Bills & Utilities": "💡", "Insurance": "🛡️", "Health": "💊", "Travel & Trips": "🧳", "Entertainment": "🎬", "Rent & Housing": "🏠",
  "Parents & Family": "👪", "Card Bill": "💳", "EMI & Loans": "🏦", "Cash": "💵", "Fees & Charges": "🧾", "Uncategorised": "❓",
  "Investments": "📈", "Salary": "💼", "Interest": "🏷️", "Refunds": "↩️", "Other Income": "➕", "Self Transfer": "🔁",
  "Lending & Repayments": "🤝", "Wedding": "💍" };
const icon = (c) => ICON[c] || "🏷️";
const dayLabel = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
const daysIn = (ym) => new Date(+ym.slice(0, 4), +ym.slice(5), 0).getDate();
const nowYm = () => new Date().toISOString().slice(0, 7);

function cumSpend(list, ym) {
  const per = new Array(32).fill(0);
  list.filter((t) => t.date.startsWith(ym) && t.kind === "spend").forEach((t) => { per[+t.date.slice(8)] += signed(t); });
  let c = 0; const out = [];
  for (let d = 1; d <= daysIn(ym); d++) { c += per[d]; out.push(c); }
  return out;
}

function heroCard(list, m) {
  const prev = shiftMonth(m, -1);
  const a = cumSpend(list, m), b = cumSpend(list, prev);
  const cut = m === nowYm() ? Math.min(new Date().getDate(), a.length) : a.length;
  const spent = a[cut - 1] || 0, base = b[Math.min(cut, b.length) - 1] || 0, diff = spent - base;
  const budget = Number(S.settings.monthly_budget) || 0, hasPrev = b.some((v) => v > 0);
  const n = Math.max(a.length, b.length);
  const maxV = Math.max(1, ...a.slice(0, cut), budget || 0, ...(budget ? [] : b));
  const W = 560, H = 170, px = 6, pb = 22, pt = 12;
  const x = (i) => px + (i / (n - 1)) * (W - px * 2), y = (v) => H - pb - (v / maxV) * (H - pb - pt);
  const path = (arr, upto) => arr.slice(0, upto).map((v, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1)).join(" ");
  const ideal = budget ? `M${x(0)} ${y(0)} L${x(n - 1)} ${y(budget)}` : path(b, b.length);
  let side;
  if (budget) {
    const left = budget - spent, pct = Math.min(100, (spent / budget) * 100);
    side = `<div class="big">${inr(Math.abs(left))}</div><span class="chip-tag ${left >= 0 ? "good" : "bad"}">${left >= 0 ? "left of " + inr(budget) : "over your " + inr(budget) + " budget"}</span>
      <div class="bar ${left < 0 ? "over" : ""}"><i style="width:${pct}%"></i></div>
      <div class="small mut">Spent ${inr(spent)} so far. <button class="linklike" data-budget>Change budget</button></div>`;
  } else {
    const tag = !hasPrev ? `<span class="chip-tag neutral">No earlier month to compare with yet</span>`
      : `<span class="chip-tag ${diff <= 0 ? "good" : "bad"}">${diff <= 0 ? "▼" : "▲"} ${inr(Math.abs(diff))} ${diff <= 0 ? "under" : "over"} ${mlabel(prev)}'s pace</span>`;
    side = `<div class="big">${inr(spent)}</div>${tag}
      <div class="small mut" style="margin-top:10px">Compared with the same day last month. <button class="linklike" data-budget>Set a monthly budget</button></div>`;
  }
  const tick = [1, 8, 15, 22, n].map((d) => `<text x="${x(d - 1)}" y="${H - 5}" text-anchor="middle">${d}</text>`).join("");
  const dot = `<circle cx="${x(cut - 1)}" cy="${y(spent)}" r="5" fill="var(--accent)" stroke="var(--card)" stroke-width="2.5"/>`;
  return `<div class="card hero"><div><div class="label">${budget ? (spent <= budget ? (m === nowYm() ? "Left to spend in " : "Left unspent in ") : "Over budget in ") : (m === nowYm() ? "Spent so far in " : "Spent in ")}${mlabel(m)}</div>${side}</div>
    <svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Spending this month against the pace line">
      <path d="${ideal}" fill="none" stroke="var(--mute)" stroke-width="2" stroke-dasharray="2 6" stroke-linecap="round" opacity=".7"/>
      <path d="${path(a, cut)}" fill="none" stroke="var(--accent)" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>${dot}${tick}</svg></div>`;
}

function pillsRow(list, m) {
  const t = sumKind(list, m), left = t.income - t.spend - t.invest;
  const p = (k, v, cls, ic) => `<div class="pill"><div class="k"><span>${ic}</span>${k}</div><div class="v ${cls || ""}">${inr(v)}</div></div>`;
  return `<div class="pills">${p("Income", t.income, "in", "⬇️")}${p("Spent", t.spend, "", "⬆️")}${p("Invested", t.invest, "", "📈")}${p("Left over", left, left < 0 ? "warn-t" : "", "💰")}</div>`;
}

function topCats() {
  const n = {};
  S.transactions.forEach((t) => { if (t.kind === "spend" && t.category !== "Uncategorised") n[t.category] = (n[t.category] || 0) + 1; });
  const arr = Object.entries(n).sort((a, b) => b[1] - a[1]).map(([c]) => c).slice(0, 5);
  return arr.length ? arr : ["Food & Dining", "Groceries & Quick Commerce", "Transport & Fuel", "Shopping", "Parents & Family"];
}

function homeReview(list, m) {
  const unc = list.filter((t) => t.date.startsWith(m) && t.category === "Uncategorised" && t.direction === "debit").sort((x, y) => y.amount - x.amount);
  if (!unc.length) return "";
  const total = unc.reduce((n, t) => n + t.amount, 0), cats = topCats();
  return `<div class="card"><div class="sechead"><h2>To review · ${unc.length} payment${unc.length === 1 ? "" : "s"}, ${inr(total)}</h2><button class="linklike" data-uncat>See all</button></div>
    ${unc.slice(0, 3).map((t) => `<div class="review-item"><div class="rv-top"><div class="avatar">❓</div><div class="mid" style="flex:1;min-width:0">
      <div class="mname" style="font-weight:600">${esc(t.merchant === "Unknown" ? "Payment with no payee in the SMS" : t.merchant)}</div>
      <div class="msub small mut">${dayLabel(t.date)} · ${t.bank}${t.account ? " ····" + t.account : ""}</div></div><div style="font-weight:650">${inr(t.amount, 0)}</div></div>
      <div class="chips">${cats.map((c) => `<button class="chip" data-fix="${t.id}" data-cat="${esc(c)}">${icon(c)} ${esc(c)}</button>`).join("")}</div></div>`).join("")}</div>`;
}

function homeRings(list, m) {
  const prev = shiftMonth(m, -1);
  const cur = groupSum(list.filter((t) => t.date.startsWith(m) && t.kind === "spend"), (t) => t.category);
  const prv = Object.fromEntries(groupSum(list.filter((t) => t.date.startsWith(prev) && t.kind === "spend"), (t) => t.category));
  if (!cur.length) return `<div class="card"><div class="sechead"><h2>Where it went</h2></div><div class="mut">No spending in this month.</div></div>`;
  const C = 2 * Math.PI * 30;
  const ring = ([name, v]) => {
    const p = prv[name], ratio = p ? v / p : null;
    const col = ratio === null ? "var(--accent)" : ratio > 1 ? "var(--bad)" : ratio > 0.8 ? "var(--warn)" : "var(--good)";
    const fill = ratio === null ? 1 : Math.min(ratio, 1);
    const sub = ratio === null ? "new this month" : Math.abs(v - p) < 1 ? "same as last month" : v > p ? `${short(v - p)} over` : `${short(p - v)} left`;
    return `<div class="ring" data-cat="${esc(name)}" title="${esc(name)}: ${inr(v)} this month, ${p ? inr(p) : "nothing"} last month">
      <svg viewBox="0 0 74 74"><circle cx="37" cy="37" r="30" fill="none" stroke="var(--line)" stroke-width="7"/>
      <circle cx="37" cy="37" r="30" fill="none" stroke="${col}" stroke-width="7" stroke-linecap="round" stroke-dasharray="${(C * fill).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 37 37)"/>
      <text x="37" y="45" text-anchor="middle" style="font-size:24px;fill:currentColor">${icon(name)}</text></svg>
      <div class="rv">${inr(v)}</div><div class="rn">${esc(name)}</div><div class="rs" style="color:${col}">${sub}</div></div>`;
  };
  return `<div class="card"><div class="sechead"><h2>Where it went · ${mlabel(m)}</h2><span class="small mut">ring = this month against ${mlabel(prev)}</span></div>
    <div class="rings">${cur.slice(0, 8).map(ring).join("")}</div></div>`;
}

function homeInsights(list, m) {
  const prev = shiftMonth(m, -1);
  const cur = Object.fromEntries(groupSum(list.filter((t) => t.date.startsWith(m) && t.kind === "spend"), (t) => t.category));
  const prv = Object.fromEntries(groupSum(list.filter((t) => t.date.startsWith(prev) && t.kind === "spend"), (t) => t.category));
  const out = [];
  const up = Object.keys(cur).map((c) => [c, cur[c] - (prv[c] || 0), prv[c] || 0]).filter(([c, d, p]) => p > 0 && d >= 1000 && cur[c] >= p * 1.25).sort((x, y) => y[1] - x[1])[0];
  if (up) out.push({ cls: "bad", ic: "📈", tx: `<b>${esc(up[0])}</b> is up <b>${Math.round((up[1] / up[2]) * 100)}%</b> compared with ${mlabel(prev)} (${inr(up[1])} more).` });
  const down = Object.keys(prv).map((c) => [c, prv[c] - (cur[c] || 0), prv[c]]).filter(([c, d, p]) => d >= 1000 && (cur[c] || 0) <= p * 0.75).sort((x, y) => y[1] - x[1])[0];
  if (down) out.push({ cls: "good", ic: "🎉", tx: `You spent <b>${inr(down[1])} less</b> on <b>${esc(down[0])}</b> than in ${mlabel(prev)}.` });
  const mp = list.filter((t) => t.date.startsWith(m) && t.kind === "spend" && t.direction === "debit").sort((x, y) => y.amount - x.amount)[0];
  if (mp) out.push({ cls: "", ic: "💸", tx: `Biggest payment: <b>${inr(mp.amount)}</b> on ${dayLabel(mp.date)}${mp.merchant !== "Unknown" ? " to <b>" + esc(mp.merchant) + "</b>" : ""} (${esc(mp.category)}).` });
  const payees = groupSum(list.filter((t) => t.date.startsWith(m) && t.kind === "spend" && t.merchant !== "Unknown"), (t) => t.merchant)[0];
  if (payees && out.length < 3) out.push({ cls: "", ic: "👤", tx: `Most paid: <b>${esc(payees[0])}</b>, ${inr(payees[1])} this month.` });
  if (!out.length) return "";
  return `<div class="insights" style="margin-bottom:16px">${out.slice(0, 3).map((i) => `<div class="insight ${i.cls}"><div class="t">${i.ic}</div><div class="b">${i.tx}</div></div>`).join("")}</div>`;
}

function txRow(t, withSelect) {
  const opts = (sel) => S.settings.categories.map((c) => `<option ${c.name === sel ? "selected" : ""}>${esc(c.name)}</option>`).join("");
  return `<div class="tx ${fresh.has(t.id) ? "fresh" : ""}"><div class="avatar">${icon(t.category)}</div>
    <div class="mid"><div class="mname" title="${esc(t.raw)}">${esc(t.merchant === "Unknown" ? "No payee in the SMS" : t.merchant)}</div>
    <div class="msub">${esc(t.category)} · ${t.bank}${t.account ? " ····" + t.account : ""}</div></div>
    ${withSelect ? `<select data-id="${t.id}" class="cat-sel">${opts(t.category)}</select>` : ""}
    <div class="amount ${t.direction === "credit" ? "in" : ""}">${t.direction === "credit" ? "+" : "-"}${inr(t.amount, 2)}</div>
    ${withSelect ? `<button class="btn small" data-del="${t.id}" title="Remove this transaction">✕</button>` : ""}</div>`;
}
function groupedRows(rows, withSelect) {
  let html = "", day = "", dayRows = [];
  const flush = () => { if (!dayRows.length) return;
    const tot = dayRows.filter((t) => t.kind === "spend").reduce((n, t) => n + signed(t), 0);
    html += `<div class="dayhead"><span>${dayLabel(day)}</span><span>${tot ? "spent " + inr(tot) : ""}</span></div>` + dayRows.map((t) => txRow(t, withSelect)).join(""); dayRows = []; };
  rows.forEach((t) => { if (t.date !== day) { flush(); day = t.date; } dayRows.push(t); });
  flush();
  return html;
}

function vOverview() {
  if (!S.transactions.length) return vOverviewOld();
  const accts = accountList();
  if (scope !== "all" && !accts.find((a) => a.key === scope)) scope = "all";
  const list = scoped(), months = monthsOf(list);
  if (!months.includes(month)) month = months[months.length - 1] || month;
  const totalBal = accts.reduce((n, a) => { const b = latestBalance(a.key, accts); return n + (b ? b.bal : 0); }, 0);
  const chips = [`<div class="acct ${scope === "all" ? "on" : ""}" data-scope="all"><div class="a-top">All accounts</div><div class="a-bal">${inr(totalBal)}</div><div class="a-sub">${accts.length} bank account${accts.length === 1 ? "" : "s"}</div></div>`]
    .concat(accts.map((a) => { const b = latestBalance(a.key, accts);
      return `<div class="acct ${scope === a.key ? "on" : ""}" data-scope="${a.key}"><div class="a-top">${esc(a.bank)} ····${esc(a.last4)}</div><div class="a-bal">${b ? inr(b.bal) : "-"}</div><div class="a-sub">${b ? "as of " + dayLabel(b.date) : "no balance yet"}</div></div>`; }));
  const scopeName = scope === "all" ? "All accounts" : (() => { const a = accts.find((x) => x.key === scope); return `${a.bank} ····${a.last4}`; })();
  const recent = list.filter((t) => t.date.startsWith(month)).slice(0, 12);
  return `<div class="pagehead"><div><h1 class="page">Home</h1><div class="mut small">${esc(scopeName)}</div></div>
      <div class="monthnav"><button data-mv="-1" aria-label="Previous month">‹</button><div class="m">${mlabel(month)}</div><button data-mv="1" aria-label="Next month">›</button></div></div>
    <div class="accts">${chips.join("")}</div>
    ${heroCard(list, month)}${pillsRow(list, month)}${homeInsights(list, month)}
    <div class="grid ${homeReview(list, month) ? "two" : ""}" style="margin-bottom:16px">${homeReview(list, month)}${homeRings(list, month)}</div>
    <div class="card" style="margin-bottom:16px"><details class="fold"><summary>Month by month</summary><div style="margin-top:14px">${monthChart(list, months)}</div></details></div>
    <div class="card"><div class="sechead"><h2>Activity · ${mlabel(month)}</h2><button class="linklike" data-alltx>See all</button></div>${groupedRows(recent, false) || '<div class="mut">Nothing yet.</div>'}</div>`;
}

function bindOverview() {
  if (!S.transactions.length) return bindOverviewOld();
  document.querySelectorAll("[data-scope]").forEach((c) => (c.onclick = () => { scope = c.dataset.scope; render(); }));
  document.querySelectorAll("[data-m]").forEach((c) => (c.onclick = () => { month = c.dataset.m; render(); }));
  document.querySelectorAll("[data-mv]").forEach((b) => (b.onclick = () => {
    const ms = monthsOf(scoped()), i = ms.indexOf(month) + (+b.dataset.mv);
    if (i >= 0 && i < ms.length) { month = ms[i]; render(); }
  }));
  document.querySelectorAll(".ring").forEach((r) => (r.onclick = () => { F.cat = r.dataset.cat; view = "tx"; render(); }));
  document.querySelectorAll("[data-uncat]").forEach((b) => (b.onclick = () => { F.cat = "Uncategorised"; view = "tx"; render(); }));
  document.querySelectorAll("[data-alltx]").forEach((b) => (b.onclick = () => { F.cat = ""; view = "tx"; render(); }));
  document.querySelectorAll("[data-fix]").forEach((b) => (b.onclick = async () => {
    await post("/api/tx/category", { id: b.dataset.fix, category: b.dataset.cat, remember: true });
    toast(`Filed under ${b.dataset.cat}. Future payments to the same payee follow.`); load();
  }));
  document.querySelectorAll("[data-budget]").forEach((b) => (b.onclick = async () => {
    const cur = S.settings.monthly_budget || "";
    const v = prompt("Monthly spending budget in rupees (leave empty to remove it):", cur);
    if (v === null) return;
    const n = parseFloat(String(v).replace(/[,\s₹]/g, ""));
    await post("/api/settings", { monthly_budget: isNaN(n) || n <= 0 ? null : n }); load();
  }));
}

function vTx() {
  const cats = S.settings.categories;
  let list = S.transactions.filter((t) => inMonth(t, month));
  if (F.bank) list = list.filter((t) => t.bank === F.bank);
  if (F.cat) list = list.filter((t) => t.category === F.cat);
  if (F.dir) list = list.filter((t) => t.direction === F.dir);
  if (F.q) { const q = F.q.toLowerCase(); list = list.filter((t) => (t.merchant + " " + t.raw + " " + t.category).toLowerCase().includes(q)); }
  const opts = (sel) => cats.map((c) => `<option ${c.name === sel ? "selected" : ""}>${esc(c.name)}</option>`).join("");
  const total = list.filter((t) => t.kind === "spend").reduce((n, t) => n + signed(t), 0);
  return `<h1 class="page" style="margin-bottom:14px">Transactions</h1>${monthBar()}
  <div class="filters">
    <input type="search" id="f-q" placeholder="Search payee or message" value="${esc(F.q)}">
    <select id="f-bank"><option value="">All banks</option><option ${F.bank === "DBS" ? "selected" : ""}>DBS</option><option ${F.bank === "PNB" ? "selected" : ""}>PNB</option></select>
    <select id="f-cat"><option value="">All categories</option>${opts(F.cat)}</select>
    <select id="f-dir"><option value="">In and out</option><option value="debit" ${F.dir === "debit" ? "selected" : ""}>Out</option><option value="credit" ${F.dir === "credit" ? "selected" : ""}>In</option></select>
    <label class="small"><input type="checkbox" id="f-rem" ${F.remember ? "checked" : ""}> Remember my choice for this payee</label>
  </div>
  <div class="card"><div class="small mut" style="margin-bottom:4px">${list.length} transactions · spent ${inr(total)}</div>
    ${groupedRows(list.slice(0, 300), true) || '<div class="empty">Nothing matches.</div>'}
    ${list.length > 300 ? `<div class="mut small" style="padding:10px">Showing 300 of ${list.length}. Narrow the filters.</div>` : ""}</div>`;
}

/* theme: automatic (system), light or dark, remembered in this browser */
(function () {
  const apply = (t) => { if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; };
  const q = new URLSearchParams(location.search).get("theme");
  let t = q || localStorage.getItem("sm-theme") || "auto"; apply(t);
  const btn = document.getElementById("theme");
  if (btn) btn.onclick = () => { t = t === "auto" ? "light" : t === "light" ? "dark" : "auto"; localStorage.setItem("sm-theme", t); apply(t); toast("Theme: " + t); };
})();


/* sync with this Mac's Messages: when the page opens (at most every 30 min) and on demand */
let syncAsked = false;
async function syncNow(manual) {
  const r = await post("/api/refresh", {});
  if (manual) toast(r.started ? "Syncing your messages… new payments appear in a minute." : "A sync is already running.");
  load();
}
function maybeAutoSync() {
  if (syncAsked || !S) return;
  syncAsked = true;
  const r = S.refresh || {}, last = r.last_end ? new Date(r.last_end).getTime() : 0;
  if (S.settings.auto_refresh === true && !r.running && Date.now() - last > 30 * 60 * 1000) syncNow(false);
}
setTimeout(() => { const b = document.getElementById("syncbtn"); if (b) b.onclick = () => syncNow(true); maybeAutoSync(); }, 1500);
