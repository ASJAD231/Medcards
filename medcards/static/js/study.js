/* Flashcards (spaced repetition) and quiz views. */
"use strict";
(function (MC) {
  var esc = MC.esc;
  function catOptions(sel, allLabel) {
    return '<option value="">' + allLabel + "</option>" + MC.state.categories.map(function (c) {
      return '<option value="' + esc(c.slug) + '"' + (c.slug === sel ? " selected" : "") + ">" + esc(c.name) + "</option>";
    }).join("");
  }

  /* ---------------- Flashcards ---------------- */
  MC.route("flashcards", async function (args) {
    if (!MC.state.user) return MC.requireLogin("study flashcards");
    var category = args[0] && args[0] !== "bookmarked" ? args[0] : "";
    var onlyBm = args[0] === "bookmarked";
    var queue = [], reviewed = 0, revealed = false, busy = false, info = {};

    var app = MC.render("<h1>Flashcards</h1>" +
      '<div class="row spread"><div class="row"><label class="small" for="fcCat">Specialty</label><select id="fcCat">' + catOptions(category, "All specialties") + "</select>" +
      '<label class="small row"><input type="checkbox" id="fcBm"' + (onlyBm ? " checked" : "") + "> Bookmarks only</label></div></div>" +
      '<div id="fc"></div>');

    async function loadQueue() {
      var url = "/cards/queue?category=" + encodeURIComponent(category) + (onlyBm ? "&bookmarked=1" : "");
      var d = await MC.api("GET", url); queue = d.cards; info = d; revealed = false; draw();
    }

    function counters() {
      var due = queue.filter(function (c) { return !c.is_new; }).length, nw = queue.filter(function (c) { return c.is_new; }).length;
      return '<div class="counters"><span class="counter rose">Due: ' + due + '</span><span class="counter sky">New: ' + nw + '</span><span class="counter mint">Reviewed this session: ' + reviewed + "</span></div>";
    }

    function draw() {
      var box = MC.$("#fc");
      if (!queue.length) {
        box.innerHTML = counters() + '<div class="card center"><h2>' + (reviewed ? "Nice work – you're all caught up!" : "No cards due right now") + "</h2>" +
          '<p class="muted">' + (info.new_unseen > 0 && info.new === 0 ? "You reached today's limit of " + info.new_limit + " new cards. " : "") +
          (onlyBm ? "Bookmark more terms to practise them here. " : "") + "Cards you marked “Again” return after 10 minutes.</p>" +
          '<div class="row center"><button class="btn" id="refresh">Check again</button><a class="btn soft" href="#/quiz">Take a quiz</a><a class="btn ghost" href="#/dashboard">See progress</a></div></div>';
        MC.$("#refresh").addEventListener("click", loadQueue); return;
      }
      var c = queue[0]; var p = c.preview;
      box.innerHTML = counters() + '<div class="flip' + (revealed ? " flipped" : "") + '" id="flip"><div class="flip-inner">' +
        '<div class="face front"><span class="chip ' + esc(c.color) + '">' + esc(c.category_name) + (c.is_new ? " · new" : "") + '</span><div class="term">' + esc(c.term) + "</div>" +
        (c.pronunciation ? '<div class="pron">/' + esc(c.pronunciation) + "/</div>" : "") + "</div>" +
        '<div class="face back"><h3>' + esc(c.term) + '</h3><p class="def">' + esc(c.definition) + "</p>" +
        (c.synonyms.length ? '<p class="small muted">Also: ' + c.synonyms.map(esc).join(", ") + "</p>" : "") + '<p class="ex">' + esc(c.example) + "</p></div></div></div>" +
        '<div id="actions" class="center mt">' + (revealed
          ? '<div class="ratings">' + [1, 2, 3, 4].map(function (r) { return '<button class="rate r' + r + '" data-rate="' + r + '">' + ["Again", "Hard", "Good", "Easy"][r - 1] + "<small>" + esc(p[r]) + "</small></button>"; }).join("") + "</div>"
          : '<button class="btn" id="reveal">Show answer</button> <p class="muted small mt">Keyboard: <kbd>Space</kbd> reveals, <kbd>1</kbd>–<kbd>4</kbd> rates</p>') + "</div>" +
        '<div class="center mt"><button class="star" data-star="' + c.id + '" aria-pressed="' + c.bookmarked + '" aria-label="Bookmark this card">' + (c.bookmarked ? "★" : "☆") + "</button></div>";
      MC.applyBars(box);
      var rv = MC.$("#reveal"); if (rv) rv.addEventListener("click", reveal);
      MC.$$("[data-rate]", box).forEach(function (b) { b.addEventListener("click", function () { rate(+b.getAttribute("data-rate")); }); });
      MC.bindStars(box);
    }

    function reveal() { if (!queue.length || revealed) return; revealed = true; draw(); }

    async function rate(r) {
      if (busy || !revealed || !queue.length) return; busy = true;
      var c = queue[0];
      try {
        await MC.api("POST", "/cards/" + c.id + "/review", { rating: r });
        queue.shift(); reviewed++; c.is_new = false;
        if (r === 1) { c.preview = { 1: "10 min", 2: "1 day", 3: "1 day", 4: "4 days" }; queue.splice(Math.min(3, queue.length), 0, c); }
        revealed = false; draw();
      } catch (e) { MC.toast(e.message); } finally { busy = false; }
    }

    function onKey(ev) {
      var t = ev.target.tagName; if (t === "INPUT" || t === "SELECT" || t === "TEXTAREA" || t === "BUTTON" || t === "A") return;
      if (ev.key === " " || ev.key === "Enter") { ev.preventDefault(); reveal(); }
      else if (revealed && "1234".indexOf(ev.key) >= 0 && ev.key) rate(+ev.key);
    }
    document.addEventListener("keydown", onKey); MC._cleanup = function () { document.removeEventListener("keydown", onKey); };

    MC.$("#fcCat").addEventListener("change", function (e) { category = e.target.value; loadQueue(); });
    MC.$("#fcBm").addEventListener("change", function (e) { onlyBm = e.target.checked; loadQueue(); });
    await loadQueue();
  });

  /* ---------------- Quiz ---------------- */
  MC.route("quiz", async function () {
    var qs = [], i = 0, answered = false;
    var note = MC.state.user ? "Your score is saved to your dashboard." : "You are not logged in, so this score will not be saved.";
    var app = MC.render("<h1>Quiz</h1>" + '<div class="card" id="qbox"></div>');
    var box = MC.$("#qbox");

    function setup() {
      box.innerHTML = "<h2>Test yourself</h2><p class=\"muted\">Multiple-choice questions mix “which term?” and “which definition?”. You get feedback after every answer. " + esc(note) + "</p>" +
        '<label for="qCat">Specialty</label><select id="qCat">' + catOptions("", "All specialties") + "</select>" +
        '<label for="qN">Number of questions</label><select id="qN"><option>5</option><option selected>10</option><option>15</option><option>20</option></select>' +
        '<p class="mt"><button class="btn" id="start">Start quiz</button></p>';
      MC.$("#start").addEventListener("click", start);
    }

    async function start() {
      var d = await MC.api("GET", "/quiz/new?category=" + encodeURIComponent(MC.$("#qCat").value) + "&n=" + MC.$("#qN").value);
      qs = d.questions; i = 0; show();
    }

    function show() {
      var q = qs[i]; answered = false;
      box.innerHTML = '<div class="row spread small muted"><span>Question ' + (i + 1) + " of " + qs.length + "</span>" + MC.catChip("", q.category, "lavender") + "</div>" +
        '<div class="progressbar" role="progressbar" aria-valuemin="0" aria-valuemax="' + qs.length + '" aria-valuenow="' + i + '"><i data-w="' + Math.round(100 * i / qs.length) + '"></i></div>' +
        '<h2 class="mt">' + esc(q.prompt) + '</h2><p class="explain">' + esc(q.stem) + "</p>" +
        '<div class="options">' + q.options.map(function (o) { return '<button class="option" data-id="' + o.id + '">' + esc(o.text) + "</button>"; }).join("") + "</div>" +
        '<div id="fb"></div>';
      MC.applyBars(box);
      MC.$$(".option", box).forEach(function (b) { b.addEventListener("click", function () { answer(+b.getAttribute("data-id")); }); });
    }

    async function answer(choice) {
      if (answered) return; answered = true;
      var r = await MC.api("POST", "/quiz/answer", { question: i, choice: choice });
      MC.$$(".option", box).forEach(function (b) {
        var id = +b.getAttribute("data-id"); b.disabled = true;
        if (id === r.correct_id) b.classList.add("correct"); else if (id === choice) b.classList.add("wrong");
      });
      var last = i === qs.length - 1;
      MC.$("#fb").innerHTML = '<div class="explain"><strong>' + (r.correct ? "Correct!" : "Not quite.") + "</strong> <strong>" + esc(r.explanation.term) + "</strong>: " + esc(r.explanation.definition) +
        '<br><span class="muted small">Example: ' + esc(r.explanation.example) + "</span></div>" +
        '<p class="mt"><button class="btn" id="next">' + (last ? "See results" : "Next question") + "</button></p>";
      MC.$("#next").addEventListener("click", function () { if (last) finish(); else { i++; show(); } });
      MC.$("#next").focus();
    }

    async function finish() {
      var r = await MC.api("POST", "/quiz/finish", {});
      var msg = r.percent >= 80 ? "Excellent work!" : r.percent >= 50 ? "Good effort – review the misses below." : "Keep practising – flashcards will help.";
      box.innerHTML = '<div class="center"><p class="score">' + r.score + "/" + r.total + '</p><h2>' + r.percent + "% · " + msg + "</h2><p class=\"muted\">" + (r.saved ? "Saved to your dashboard." : "Log in to save scores and track progress.") + "</p></div>" +
        '<div class="section-label">Review</div><div class="tags">' + r.results.map(function (x) {
          return '<a class="chip ' + (x.correct ? "mint" : "rose") + '" href="#/term/' + x.id + '">' + (x.correct ? "✓ " : "✗ ") + esc(x.term) + "</a>";
        }).join("") + '</div><div class="row center mt"><button class="btn" id="again">New quiz</button><a class="btn soft" href="#/flashcards">Study flashcards</a></div>';
      MC.$("#again").addEventListener("click", setup);
    }
    setup();
  });
})(window.MC);
