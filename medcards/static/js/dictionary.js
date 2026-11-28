/* Home, dictionary search and term pages. */
"use strict";
(function (MC) {
  var esc = MC.esc;

  function starBtn(t) {
    return '<button class="star" data-star="' + t.id + '" aria-pressed="' + (!!t.bookmarked) + '" aria-label="Bookmark ' + esc(t.term) + '" title="Bookmark">' + (t.bookmarked ? "★" : "☆") + "</button>";
  }

  MC.bindStars = function (root) {
    MC.$$("[data-star]", root).forEach(function (b) {
      b.addEventListener("click", async function (ev) {
        ev.preventDefault(); ev.stopPropagation();
        if (!MC.state.user) { MC.toast("Log in to save bookmarks."); location.hash = "#/login"; return; }
        try {
          var r = await MC.api("POST", "/bookmarks/" + b.getAttribute("data-star"));
          b.setAttribute("aria-pressed", r.bookmarked); b.textContent = r.bookmarked ? "★" : "☆";
          MC.toast(r.bookmarked ? "Bookmark saved" : "Bookmark removed");
          if (b.hasAttribute("data-remove-row")) { var row = b.closest("[data-row]"); row && row.remove(); }
        } catch (e) { MC.toast(e.message); }
      });
    });
  };

  MC.resultRow = function (t, withRemove) {
    return '<a class="card result" data-row href="#/term/' + t.id + '"><div><h3>' + esc(t.term) + "</h3>" +
      MC.catChip(t.category, t.category_name, t.color) + (t.pronunciation ? ' <span class="pron small">/' + esc(t.pronunciation) + "/</span>" : "") +
      (t.match === "fuzzy" ? ' <span class="chip butter">similar spelling</span>' : "") +
      "<p>" + esc(t.short) + "</p></div>" + starBtn(t).replace("<button", "<button" + (withRemove ? " data-remove-row" : "")) + "</a>";
  };

  /* ---------- Home ---------- */
  MC.route("home", async function () {
    var cats = MC.state.categories;
    var r = await MC.api("GET", "/random"); var t = r.term;
    MC.render(
      '<section class="hero"><div><h1>Learn medical terms that stick.</h1>' +
      '<p class="lead">Look up ' + MC.state.total + ' terms across ten specialties, then review them as flashcards that come back just before you forget.</p>' +
      '<form class="searchbar" id="homeSearch" role="search"><input type="search" id="homeQ" placeholder="Search a term, synonym or abbreviation…" aria-label="Search the dictionary" maxlength="80"><button class="btn">Search</button></form>' +
      '<p class="muted small">Try “hct”, “nephron” or a misspelling like “anurysm”.</p></div>' +
      '<div><div class="flip" id="heroCard"><div class="flip-inner"><div class="face front"><span class="chip ' + esc(t.color) + '">' + esc(t.category_name) + '</span><div class="term">' + esc(t.term) + "</div>" +
      (t.pronunciation ? '<div class="pron">/' + esc(t.pronunciation) + "/</div>" : "") + '<p class="muted small">Tap the card to flip it</p></div>' +
      '<div class="face back"><h3>' + esc(t.term) + '</h3><p class="def">' + esc(t.definition) + '</p><p class="ex">' + esc(t.example) + "</p></div></div></div>" +
      '<div class="row center mt"><button class="btn soft sm" id="another">Show another</button><a class="btn sm" href="#/flashcards">Start studying</a></div></div></section>' +
      '<h2>Browse by specialty</h2><div class="grid cats">' + cats.map(function (c) {
        return '<a class="cat-tile ' + esc(c.color) + '" href="#/dictionary/' + esc(c.slug) + '"><b>' + esc(c.name) + "</b><span>" + c.count + " terms</span></a>";
      }).join("") + "</div>");
    var hero = MC.$("#heroCard");
    hero.addEventListener("click", function () { hero.classList.toggle("flipped"); });
    MC.$("#another").addEventListener("click", function () { MC.go(); });
    MC.$("#homeSearch").addEventListener("submit", function (ev) {
      ev.preventDefault(); var q = MC.$("#homeQ").value.trim();
      location.hash = "#/dictionary" + (q ? "?q=" + encodeURIComponent(q) : "");
    });
  });

  /* ---------- Dictionary ---------- */
  MC.route("dictionary", async function (args) {
    var category = ""; var q = "";
    var first = (args[0] || "");
    if (first.indexOf("?") === 0) { q = decodeURIComponent(first.slice(3)); }
    else if (first) { var qi = first.indexOf("?q="); category = qi < 0 ? first : first.slice(0, qi); if (qi >= 0) q = decodeURIComponent(first.slice(qi + 3)); }
    var page = 1, timer = null, seq = 0;
    var chips = '<button class="filter lavender" data-cat="" aria-pressed="' + (!category) + '">All</button>' + MC.state.categories.map(function (c) {
      return '<button class="filter ' + esc(c.color) + '" data-cat="' + esc(c.slug) + '" aria-pressed="' + (c.slug === category) + '">' + esc(c.name) + "</button>";
    }).join("");
    var app = MC.render("<h1>Dictionary</h1>" +
      '<input type="search" id="q" placeholder="Search terms, synonyms, abbreviations…" aria-label="Search the dictionary" maxlength="80" value="' + esc(q) + '" autocomplete="off">' +
      '<div class="filters" role="group" aria-label="Filter by specialty">' + chips + '</div><p class="muted small" id="count" aria-live="polite"></p><div id="list"></div><div class="center"><button class="btn soft" id="more" hidden>Show more</button></div>');
    var list = MC.$("#list"), more = MC.$("#more"), count = MC.$("#count");

    async function load(reset) {
      if (reset) { page = 1; list.innerHTML = ""; }
      var my = ++seq; var val = MC.$("#q").value.trim();
      var data = await MC.api("GET", "/terms?q=" + encodeURIComponent(val) + "&category=" + encodeURIComponent(category) + "&page=" + page + "&per=24");
      if (my !== seq) return;
      var html = "";
      if (data.did_you_mean && page === 1) html += '<p class="card">No exact match. Did you mean <strong>' + esc(data.did_you_mean) + "</strong>?</p>";
      html += data.results.map(function (t) { return MC.resultRow(t); }).join("");
      if (reset && !data.results.length) html = '<div class="card center"><h3>No terms found</h3><p class="muted">Check the spelling, try a synonym, or choose “All” specialties.</p></div>';
      list.insertAdjacentHTML("beforeend", html); MC.bindStars(list);
      count.textContent = data.total + (data.total === 1 ? " term" : " terms") + (val ? ' for “' + val + "”" : "");
      more.hidden = page * data.per >= data.total;
    }
    MC.$("#q").addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(function () { load(true); }, 220); });
    more.addEventListener("click", function () { page++; load(false); });
    MC.$$(".filter", app).forEach(function (b) {
      b.addEventListener("click", function () {
        category = b.getAttribute("data-cat");
        MC.$$(".filter", app).forEach(function (x) { x.setAttribute("aria-pressed", x === b); });
        load(true);
      });
    });
    await load(true);
  });

  /* ---------- Term page ---------- */
  MC.route("term", async function (args) {
    var r = await MC.api("GET", "/terms/" + encodeURIComponent(args[0] || "0")); var t = r.term;
    var rel = t.related.map(function (x) {
      return x.id ? '<a class="chip lavender" href="#/term/' + x.id + '">' + esc(x.name) + "</a>" : '<span class="chip">' + esc(x.name) + "</span>";
    }).join("");
    MC.render('<article class="term-page card"><div class="row spread"><div><h1>' + esc(t.term) + "</h1>" +
      MC.catChip(t.category, t.category_name, t.color) + (t.pronunciation ? ' <span class="pron">/' + esc(t.pronunciation) + "/</span>" : "") + "</div>" + starBtn(t) + "</div>" +
      '<div class="section-label">Definition</div><p class="def">' + esc(t.definition) + "</p>" +
      (t.synonyms.length ? '<div class="section-label">Synonyms and abbreviations</div><div class="tags">' + t.synonyms.map(function (s) { return '<span class="chip sky">' + esc(s) + "</span>"; }).join("") + "</div>" : "") +
      '<div class="section-label">Example</div><p class="explain">' + esc(t.example) + "</p>" +
      (rel ? '<div class="section-label">Related terms</div><div class="tags">' + rel + "</div>" : "") +
      '<p><a href="#/dictionary/' + esc(t.category) + '">← More in ' + esc(t.category_name) + "</a></p></article>");
    MC.bindStars(MC.$("#app"));
  });
})(window.MC);
