/* App start-up. */
"use strict";
(async function (MC) {
  try {
    var results = await Promise.all([MC.api("GET", "/me"), MC.api("GET", "/categories")]);
    MC.state.user = results[0].user;
    MC.state.categories = results[1].categories;
    MC.state.total = results[1].total;
  } catch (e) {
    MC.$("#app").innerHTML = '<div class="card gate"><h2>Cannot reach the server</h2><p class="muted">Please check your connection and reload.</p></div>';
    return;
  }
  MC.drawAccount();
  window.addEventListener("hashchange", MC.go);
  MC.go();
})(window.MC);
