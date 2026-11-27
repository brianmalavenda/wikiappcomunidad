// Tema claro/oscuro (se aplica antes de pintar) y menú lateral en móvil.
(function () {
  var root = document.documentElement;
  try { var t = localStorage.getItem("theme"); if (t) root.dataset.theme = t; } catch (e) {}
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-act]");
    if (b && b.dataset.act === "theme") {
      var dark = root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
      root.dataset.theme = dark ? "light" : "dark";
      try { localStorage.setItem("theme", root.dataset.theme); } catch (x) {}
    } else if (b && b.dataset.act === "menu") {
      var s = document.getElementById("side"); if (s) s.classList.toggle("open");
    } else if (e.target.closest(".side a")) {
      var s2 = document.getElementById("side"); if (s2) s2.classList.remove("open");
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
      var i = document.querySelector(".find input[name=q]"); if (i) { e.preventDefault(); i.focus(); }
    }
  });
})();
