/**
 * The files a page starts with, asked for again when one does not arrive (UX-372). A first visit has no service worker yet: when the
 * server or the network let the style sheet go, the page stayed without any style; when it was one of the scripts, the crest
 * stayed on the screen for good. Each is asked for again after a moment. A browser that remembers the failure of a script
 * (Safari and Firefox did until 2026) needs a new page: it is loaded once the server answers, twice a minute at most.
 *
 * It runs in the document's head, before the app: plain script, no dependency, nothing of the reader's.
 */
export const FIRST_FILES_AGAIN = `(function () {
  var waits = [400, 1500, 4000], key = "predigol.startedAgainAt";
  function newPage() {
    var last = [];
    try { last = JSON.parse(sessionStorage.getItem(key) || "[]"); } catch (e) {}
    last = last.filter(function (at) { return Date.now() - at < 60000; });
    if (last.length > 1) return;
    fetch(location.href, { cache: "no-store" }).then(function (answer) {
      if (!answer.ok) throw 0;
      try { sessionStorage.setItem(key, JSON.stringify(last.concat(Date.now()))); } catch (e) { return; }
      location.reload();
    }).catch(function () { setTimeout(newPage, 2000); });
  }
  function again(file, script) {
    if (file.gone) return;
    file.gone = true;
    var asked = Number(file.getAttribute("data-asked") || 0);
    if (script && asked === 1) return newPage();
    if (asked >= waits.length) return;
    setTimeout(function () {
      var next = script ? document.createElement("script") : file.cloneNode();
      if (script) { next.type = "module"; next.async = true; next.src = file.src; }
      next.removeAttribute("data-precedence");
      next.setAttribute("data-asked", String(asked + 1));
      file.after(next);
    }, waits[asked]);
  }
  addEventListener("error", function (event) {
    var file = event.target || {};
    if (file.tagName === "LINK" && file.rel === "stylesheet") again(file);
    if (file.tagName === "SCRIPT" && file.type === "module" && file.src) again(file, true);
  }, true);
  document.querySelectorAll('link[rel="stylesheet"]').forEach(function (link) {
    if (!link.sheet || !link.sheet.cssRules.length) again(link);
  });
})()`;
