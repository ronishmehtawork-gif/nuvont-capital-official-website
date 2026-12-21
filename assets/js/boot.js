/* Runs first, before the page is drawn. It tells the stylesheet that scripts are on,
   and shows the loading screen (once per visit) so the page never flashes before it. */
(function () {
  var root = document.documentElement;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  root.classList.add("js");
  root.setAttribute("data-motion", reduced ? "reduced" : "full");
  var seen = false;
  try { seen = window.sessionStorage.getItem("nuvont-intro") === "1"; } catch (error) { seen = false; }
  if (!reduced && !seen) { root.classList.add("intro-on"); }
}());
