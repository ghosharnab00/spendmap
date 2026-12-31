#!/usr/bin/env python3
"""Builds docs/demo/, a static copy of the dashboard running on MADE-UP data, for GitHub Pages.

  python3 scripts/build_demo.py

The page cannot reach your real data: it has no server, only a small script that answers the dashboard's
requests from docs/demo/state.json.
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.environ["SPENDMAP_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, ROOT)
import server, ask  # noqa: E402
server.OFFSITE_DISABLED = True  # a demo build must never read or write your real backups

demo = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "make_demo_sms.py")], capture_output=True, text=True).stdout
server.load_state()
assert not server.STATE["transactions"], "demo build must start empty"
server.ingest_blob(demo, "demo")
server.STATE["settings"]["rules"].insert(0, {"pattern": "a sharma", "category": "Parents & Family", "builtin": False})
txs = server.computed_transactions()
chips = ["How much did I spend last month?", "What is my income each month?", "Top 5 merchants in December",
         "How much on food in November?", "What are my balances?", "How much did I save in December?", "Average monthly spending"]
answers = {q: ask.answer_offline(q, txs, server.STATE["settings"]["categories"]) for q in chips}
demo_settings = dict(server.STATE["settings"])
demo_settings["inbox_path"] = "~/Library/Mobile Documents/com~apple~CloudDocs/SpendMap/bank-sms.txt"
demo_settings["monthly_budget"] = 60000
demo_settings["offsite_backup_dir"] = "~/Library/Mobile Documents/com~apple~CloudDocs/SpendMap/backups"
state = {"version": 1, "transactions": txs, "review": [], "settings": demo_settings,
         "status": {"inbox": "demo", "messages": "off", "last_ingest": None},
         "backup": {"last_copy": "2026-12-26T21:00:00", "folder": None, "error": None, "recovered": None, "data_dir": "~/Library/Application Support/SpendMap"}, "inbox_path": "(demo)",
         "ai": {"claude_key_found": False, "model": "demo"}, "refresh": {"running": False}}

out = os.path.join(ROOT, "docs", "demo")
shutil.rmtree(out, ignore_errors=True)
os.makedirs(out)
json.dump({"state": state, "answers": answers}, open(os.path.join(out, "state.json"), "w"))
for f in ("app.js", "style.css"):
    shutil.copy(os.path.join(ROOT, "static", f), os.path.join(out, f))
html = open(os.path.join(ROOT, "static", "index.html")).read().replace('href="/style.css"', 'href="style.css"').replace(
    '<script src="/app.js"></script>', '<script src="shim.js"></script>\n<script src="app.js"></script>')
open(os.path.join(out, "index.html"), "w").write(html)
open(os.path.join(out, "shim.js"), "w").write(r'''
/* Demo shim: answers the dashboard's /api calls from state.json. Nothing is sent anywhere. */
(function () {
  const real = window.fetch.bind(window);
  let data = null;
  const load = () => data ? Promise.resolve(data) : real("state.json").then((r) => r.json()).then((d) => (data = d));
  const json = (o) => new Response(JSON.stringify(o), { headers: { "Content-Type": "application/json" } });
  window.fetch = async (url, opts) => {
    if (!String(url).includes("/api/")) return real(url, opts);
    const d = await load(), path = String(url).split("?")[0].replace(/^.*\/api\//, "/api/");
    const body = opts && opts.body ? JSON.parse(opts.body) : {};
    if (path === "/api/version") return json({ version: d.state.version });
    if (path === "/api/state") return json(d.state);
    if (path === "/api/ask") return json({ answer: d.answers[body.question] || "This demo answers the example questions only. Install Spend Map to ask anything about your own data.", mode: "offline" });
    if (path === "/api/tx/category") { const t = d.state.transactions.find((x) => x.id === body.id); if (t) t.category = body.category; d.state.version++; return json({ ok: true }); }
    if (path === "/api/settings") { Object.assign(d.state.settings, body); d.state.version++; return json({ ok: true }); }
    if (path === "/api/refresh") return json({ started: false, refresh: {} });
    return json({ ok: true });
  };
  document.addEventListener("DOMContentLoaded", () => {
    const b = document.createElement("div");
    b.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:50;background:#3d5afe;color:#fff;text-align:center;font:600 13px -apple-system,sans-serif;padding:7px";
    b.innerHTML = 'Live demo with made-up data. Nothing here is real. <a style="color:#fff" href="https://github.com/ghosharnab00/spendmap#install-macos-about-two-minutes">Install your own private copy</a>';
    document.body.prepend(b); document.body.style.paddingTop = "34px";
    const st = document.createElement("style"); st.textContent = "#syncbtn{display:none!important}@media(min-width:861px){.side{top:34px!important}}"; document.head.appendChild(st);
  });
})();
''')
print("built", out, "|", len(txs), "demo transactions")
