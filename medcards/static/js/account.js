/* Dashboard, bookmarks, login and registration views. */
"use strict";
(function (MC) {
  var esc = MC.esc;

  function barChart(days) {
    var max = Math.max.apply(null, days.map(function (d) { return d.reviews; }).concat([5]));
    var w = 560, h = 190, pad = 26, bw = (w - pad * 2) / days.length;
    var out = '<svg viewBox="0 0 ' + w + " " + h + '" width="100%" role="img" aria-label="Flashcard reviews per day for the last 14 days">';
    out += '<line x1="' + pad + '" y1="' + (h - 28) + '" x2="' + (w - pad) + '" y2="' + (h - 28) + '" stroke="#e7e1f5"/>';
    days.forEach(function (d, i) {
      var bh = Math.round((d.reviews / max) * (h - 66)), x = pad + i * bw + 4, y = h - 28 - bh;
      out += '<rect x="' + x + '" y="' + y + '" width="' + (bw - 8) + '" height="' + Math.max(bh, 2) + '" rx="6" fill="' + (i === days.length - 1 ? "#8fd9c2" : "#b3a2ee") + '"><title>' + esc(d.date) + ": " + d.reviews + " reviews</title></rect>";
      if (d.reviews) out += '<text x="' + (x + (bw - 8) / 2) + '" y="' + (y - 5) + '" text-anchor="middle">' + d.reviews + "</text>";
      if (i % 2 === 0 || i === days.length - 1) out += '<text x="' + (x + (bw - 8) / 2) + '" y="' + (h - 10) + '" text-anchor="middle">' + esc(d.date.slice(5)) + "</text>";
    });
    return out + "</svg>";
  }

  function donut(pct) {
    var r = 52, c = 2 * Math.PI * r, v = pct == null ? 0 : pct;
    return '<svg viewBox="0 0 140 140" width="160" height="160" role="img" aria-label="Accuracy ' + (pct == null ? "not available" : pct + " percent") + '">' +
      '<circle cx="70" cy="70" r="' + r + '" fill="none" stroke="#efe9fb" stroke-width="16"/>' +
      '<circle cx="70" cy="70" r="' + r + '" fill="none" stroke="#8fd9c2" stroke-width="16" stroke-linecap="round" stroke-dasharray="' + (c * v / 100).toFixed(1) + " " + c.toFixed(1) + '" transform="rotate(-90 70 70)"/>' +
      '<text x="70" y="76" text-anchor="middle" font-size="26" font-weight="700" fill="#2f2a44">' + (pct == null ? "–" : Math.round(pct) + "%") + "</text></svg>";
  }

  MC.route("dashboard", async function () {
    if (!MC.state.user) return MC.requireLogin("see your progress");
    var s = await MC.api("GET", "/stats");
    var tiles = [["Total cards", s.total_cards, "lavender"], ["Cards learned", s.cards_learned, "mint"], ["Due for review", s.due_now, "rose"],
      ["Study streak (days)", s.streak, "peach"], ["Accuracy", s.accuracy == null ? "–" : s.accuracy + "%", "sky"], ["Quizzes taken", s.quizzes_taken, "butter"]];
    MC.render("<h1>Your progress</h1><p class=\"muted\">Signed in as <strong>" + esc(MC.state.user.username) + "</strong>. Days are counted in UTC.</p>" +
      '<div class="grid tiles">' + tiles.map(function (t) { return '<div class="tile ' + t[2] + '"><div class="n">' + esc(t[1]) + '</div><div class="l">' + t[0] + "</div></div>"; }).join("") + "</div>" +
      '<div class="grid two"><div class="card"><h2>Reviews in the last 14 days</h2>' + barChart(s.chart) + "</div>" +
      '<div class="card center"><h2>Accuracy</h2>' + donut(s.accuracy) + '<p class="small muted">Flashcards (Good/Easy): ' + (s.flashcard_accuracy == null ? "–" : s.flashcard_accuracy + "%") +
      "<br>Quizzes: " + (s.quiz_accuracy == null ? "–" : s.quiz_accuracy + "%") + "</p></div></div>" +
      '<div class="card mt"><h2>Progress by specialty</h2>' + s.categories.map(function (c) {
        var pct = c.total ? Math.round(100 * c.learned / c.total) : 0;
        return '<div class="barrow"><span>' + esc(c.name) + '</span><div class="bar"><i class="' + esc(c.color) + '" data-w="' + pct + '"></i></div><span class="small muted">' + c.learned + "/" + c.total + "</span></div>";
      }).join("") + "</div>" +
      '<p class="center mt"><a class="btn" href="#/flashcards">Review ' + s.due_now + " due · " + s.new_available + ' new available</a></p>');
  });

  MC.route("bookmarks", async function () {
    if (!MC.state.user) return MC.requireLogin("see your bookmarks");
    var d = await MC.api("GET", "/bookmarks");
    var items = d.bookmarks.map(function (t) {
      return MC.resultRow({ id: t.id, term: t.term, category: t.category, category_name: t.category_name, color: t.color,
        short: t.definition, pronunciation: t.pronunciation, bookmarked: true, match: "" }, true);
    }).join("");
    MC.render("<h1>Bookmarks</h1>" + (d.bookmarks.length
      ? '<p class="row"><a class="btn" href="#/flashcards/bookmarked">Study bookmarked cards</a><span class="muted small">' + d.bookmarks.length + " saved</span></p>" + items
      : '<div class="card center"><h3>No bookmarks yet</h3><p class="muted">Tap the star on any term or flashcard to save it here.</p><a class="btn" href="#/dictionary">Browse the dictionary</a></div>'));
    MC.bindStars(MC.$("#app"));
  });

  function authForm(mode) {
    var reg = mode === "register";
    MC.render('<div class="card formcard"><h2>' + (reg ? "Create your account" : "Welcome back") + "</h2>" +
      '<form id="authForm" novalidate><label for="u">Username</label><input type="text" id="u" autocomplete="username" maxlength="30" required>' +
      '<label for="p">Password' + (reg ? " (at least 8 characters)" : "") + '</label><input type="password" id="p" autocomplete="' + (reg ? "new-password" : "current-password") + '" maxlength="128" required>' +
      '<div id="err" role="alert"></div><p class="mt"><button class="btn" id="go">' + (reg ? "Register" : "Log in") + "</button></p></form>" +
      '<p class="small muted">' + (reg ? 'Already registered? <a href="#/login">Log in</a>' : 'New here? <a href="#/register">Create an account</a>') + "</p></div>");
    MC.$("#authForm").addEventListener("submit", async function (ev) {
      ev.preventDefault();
      try {
        var r = await MC.api("POST", reg ? "/register" : "/login", { username: MC.$("#u").value, password: MC.$("#p").value });
        MC.state.user = r.user; MC.state.csrf = r.csrf; MC.drawAccount(); MC.toast("Welcome, " + r.user.username + "!"); location.hash = "#/dashboard";
      } catch (e) { MC.$("#err").innerHTML = '<div class="error">' + esc(e.message) + "</div>"; }
    });
  }
  MC.route("login", function () { authForm("login"); });
  MC.route("register", function () { authForm("register"); });

  MC.drawAccount = function () {
    var box = MC.$("#account");
    if (MC.state.user) {
      box.innerHTML = '<span class="muted">' + esc(MC.state.user.username) + '</span><button class="btn soft sm" id="logout">Log out</button>';
      MC.$("#logout").addEventListener("click", async function () {
        var r = await MC.api("POST", "/logout"); MC.state.user = null; MC.state.csrf = r.csrf; MC.drawAccount(); location.hash = "#/"; MC.go();
      });
    } else {
      box.innerHTML = '<a class="btn ghost sm" href="#/login">Log in</a><a class="btn sm" href="#/register">Sign up</a>';
    }
  };
})(window.MC);
