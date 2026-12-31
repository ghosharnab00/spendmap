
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
