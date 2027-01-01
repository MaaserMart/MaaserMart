// The site 3 behaviours (D-111). The CSP allows no inline script, so they live
// here, loaded with defer, and every page works without them. The password eye
// and the code boxes are in auth.js.
(function () {
  "use strict";
  var root = document.documentElement;

  // The bar's and the search's heights, so sticky things sit flush under them.
  var nav = document.querySelector(".nav");
  var search = document.querySelector(".search");
  function measure() {
    if (nav) root.style.setProperty("--nav-h", nav.offsetHeight + "px");
    if (search && !search.classList.contains("is-hidden")) {
      root.style.setProperty("--search-h", search.offsetHeight + "px");
    }
  }
  measure();
  window.addEventListener("resize", measure);

  // On a phone the bar folds to the kept links and More. More opens
  // the rest below. The button is made here, so without JS nothing folds.
  var navIn = nav && nav.querySelector(".nav__in");
  if (navIn && nav.querySelector(".nav__links > :not(.nav__keep), .nav__tail > *")) {
    var more = document.createElement("button");
    more.type = "button";
    more.className = "nav__more";
    more.textContent = "More";
    more.setAttribute("aria-expanded", "false");
    navIn.appendChild(more);
    nav.classList.add("nav--fold");
    measure();
    more.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      more.setAttribute("aria-expanded", open ? "true" : "false");
      more.textContent = open ? "Less" : "More";
      measure();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("is-open")) { more.click(); more.focus(); }
    });
  }

  // Listing: the search hides on scroll down and comes back on scroll up.
  if (search) {
    var last = window.scrollY;
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () {
        var y = window.scrollY;
        var down = y > last;
        var within = search.contains(document.activeElement);
        if (y < 120 || within) {
          search.classList.remove("is-hidden");
        } else if (down && y - last > 4) {
          search.classList.add("is-hidden");
        } else if (!down && last - y > 4) {
          search.classList.remove("is-hidden");
        }
        search.classList.toggle("is-stuck", y > 8);
        root.style.setProperty(
          "--search-h",
          search.classList.contains("is-hidden") ? "0px" : search.offsetHeight + "px"
        );
        last = y;
        ticking = false;
      });
    }, { passive: true });
  }

  // Filters: one control opens or closes all seven groups.
  var toggleAll = document.querySelector("[data-toggle-all]");
  if (toggleAll) {
    toggleAll.hidden = false;  // a script-only control, so it starts hidden
    var groups = Array.prototype.slice.call(document.querySelectorAll(".filters__group"));
    var sync = function () {
      var allOpen = groups.every(function (g) { return g.open; });
      toggleAll.textContent = allOpen ? "Collapse all" : "Expand all";
      toggleAll.setAttribute("aria-expanded", allOpen ? "true" : "false");
    };
    toggleAll.addEventListener("click", function () {
      var open = !groups.every(function (g) { return g.open; });
      groups.forEach(function (g) { g.open = open; });
      sync();
    });
    groups.forEach(function (g) { g.addEventListener("toggle", sync); });
    sync();
  }

  // Charity page: "Write a review" becomes "Cancel" while the form is open.
  document.querySelectorAll(".review-open").forEach(function (d) {
    var s = d.querySelector("summary");
    var closed = s.textContent;
    d.addEventListener("toggle", function () {
      s.textContent = d.open ? "Cancel" : closed;
    });
  });

  // Charity page: the aside sticks under the bar. When it is taller than the
  // window, a negative top lets it scroll only until its bottom shows, then
  // it stays put while the reviews go by.
  var aside = document.querySelector(".charity-page__aside");
  function placeAside() {
    if (!aside) return;
    var gap = 32;
    var under = (nav ? nav.offsetHeight : 0) + gap;
    var fit = window.innerHeight - aside.offsetHeight - gap;
    root.style.setProperty("--aside-top", Math.min(under, fit) + "px");
  }
  placeAside();
  window.addEventListener("resize", placeAside);
  window.addEventListener("load", placeAside);

  // Waking up (503): count down, then reload. The app's page also carries a
  // meta refresh, so it reloads without this too; this only shows the wait.
  var waking = document.querySelector("[data-retry]");
  if (waking) {
    var total = parseInt(waking.getAttribute("data-retry"), 10) || 10;
    var left = total;
    var count = waking.querySelector(".waking__count");
    var text = waking.querySelector("[data-waking-text]");
    var bar = waking.querySelector("[data-waking-bar]");
    var now = waking.querySelector("[data-waking-now]");
    if (count) count.hidden = false;
    var show = function () {
      if (text) text.textContent = "Trying again in " + left + (left === 1 ? " second" : " seconds");
      if (bar) bar.style.width = (left / total) * 100 + "%";
    };
    show();
    var timer = setInterval(function () {
      left -= 1;
      if (left <= 0) {
        clearInterval(timer);
        if (text) text.textContent = "Trying again\u2026";
        location.reload();
        return;
      }
      show();
    }, 1000);
    if (now) now.addEventListener("click", function () { location.reload(); });
  }
})();
