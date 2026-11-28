/* Core helpers: HTML escaping, API client, toast, router. */
"use strict";
window.MC = window.MC || {};
(function (MC) {
  MC.esc = function (s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };
  MC.$ = function (sel, root) { return (root || document).querySelector(sel); };
  MC.$$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  MC.state = { user: null, csrf: null, categories: [], total: 0 };

  MC.toast = function (msg) {
    var t = MC.$("#toast"); t.textContent = msg; t.classList.add("show");
    clearTimeout(MC._tt); MC._tt = setTimeout(function () { t.classList.remove("show"); }, 2200);
  };

  /* api(method, path, body) -> parsed JSON; throws Error(message, .status) */
  MC.api = async function (method, path, body) {
    var headers = { "Accept": "application/json" };
    if (method !== "GET") {
      if (!MC.state.csrf) { var c = await fetch("/api/csrf"); MC.state.csrf = (await c.json()).csrf; }
      headers["Content-Type"] = "application/json";
      headers["X-CSRF-Token"] = MC.state.csrf;
    }
    var res = await fetch("/api" + path, { method: method, headers: headers, credentials: "same-origin",
      body: body === undefined ? undefined : JSON.stringify(body) });
    var data = {};
    try { data = await res.json(); } catch (e) { /* empty body */ }
    if (!res.ok) { var er = new Error(data.error || "Something went wrong."); er.status = res.status; throw er; }
    return data;
  };

  MC.catChip = function (slug, name, color) {
    return '<span class="chip ' + MC.esc(color) + '">' + MC.esc(name) + "</span>";
  };

  /* Progress bars use style via JS (CSP forbids inline style attributes). */
  MC.applyBars = function (root) {
    MC.$$("[data-w]", root).forEach(function (el) { el.style.width = el.getAttribute("data-w") + "%"; });
  };

  /* Router: #/path/arg */
  MC.routes = {};
  MC.route = function (name, fn) { MC.routes[name] = fn; };
  MC.render = function (html) {
    var app = MC.$("#app"); app.innerHTML = html; MC.applyBars(app); return app;
  };
  MC.go = function () {
    var hash = location.hash.replace(/^#\/?/, "");
    var parts = hash.split("/"); var name = parts[0] || "home";
    MC.$$("#nav a").forEach(function (a) { a.classList.toggle("active", a.getAttribute("data-nav") === name); });
    MC._cleanup && MC._cleanup(); MC._cleanup = null;
    var fn = MC.routes[name] || MC.routes.home;
    window.scrollTo(0, 0);
    Promise.resolve(fn(parts.slice(1))).catch(function (e) {
      MC.render('<div class="card gate"><h2>Something went wrong</h2><p class="muted">' + MC.esc(e.message) + '</p><a class="btn" href="#/">Back to home</a></div>');
    });
  };

  MC.requireLogin = function (what) {
    MC.render('<div class="card gate"><h2>Log in to ' + MC.esc(what) + '</h2><p class="muted">Your progress, bookmarks and review schedule are saved to your own account.</p>' +
      '<div class="row center"><a class="btn" href="#/login">Log in</a><a class="btn soft" href="#/register">Create account</a></div></div>');
    MC.$$("#app .row").forEach(function (r) { r.classList.add("center"); });
  };
})(window.MC);
