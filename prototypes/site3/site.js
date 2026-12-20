// MaaserMart prototype site 3. The CSP allows no inline script, so all
// behaviour lives here, loaded with defer. Every page works without it.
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

  // On a phone the bar folds: the brand, the kept links and More. More opens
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

  // Password eye.
  document.querySelectorAll(".password").forEach(function (wrap) {
    var input = wrap.querySelector("input");
    var btn = wrap.querySelector(".password__toggle");
    if (!input || !btn) return;
    var show = btn.querySelector('[data-icon="show"]');
    var hide = btn.querySelector('[data-icon="hide"]');
    btn.hidden = false;
    btn.addEventListener("click", function () {
      var visible = input.type === "text";
      input.type = visible ? "password" : "text";
      btn.setAttribute("aria-label", visible ? "Show password" : "Hide password");
      btn.setAttribute("aria-pressed", visible ? "false" : "true");
      if (show) show.hidden = !visible;
      if (hide) hide.hidden = visible;
    });
  });

  // Verify page: six boxes that fill one hidden "code" input.
  document.querySelectorAll("[data-code-form]").forEach(function (form) {
    var wrap = form.querySelector(".code");
    var field = form.querySelector("[data-code-field]");
    var real = field && field.querySelector("input");
    if (!wrap || !real) return;
    var n = parseInt(wrap.getAttribute("data-length"), 10) || 6;
    field.hidden = true;
    real.removeAttribute("required");
    var hidden = document.createElement("input");
    hidden.type = "hidden";
    hidden.name = real.name;
    real.removeAttribute("name");
    form.appendChild(hidden);
    var boxes = [];
    for (var i = 0; i < n; i++) {
      var b = document.createElement("input");
      b.className = "code__box";
      b.inputMode = "numeric";
      b.autocomplete = i === 0 ? "one-time-code" : "off";
      b.maxLength = 1;
      b.setAttribute("aria-label", "Digit " + (i + 1) + " of " + n);
      wrap.appendChild(b);
      boxes.push(b);
    }
    wrap.hidden = false;
    var fill = function () {
      hidden.value = boxes.map(function (b) { return b.value; }).join("");
    };
    boxes.forEach(function (b, i) {
      b.addEventListener("input", function () {
        b.value = b.value.replace(/\D/g, "").slice(-1);
        if (b.value && boxes[i + 1]) boxes[i + 1].focus();
        fill();
      });
      b.addEventListener("keydown", function (e) {
        if (e.key === "Backspace" && !b.value && boxes[i - 1]) boxes[i - 1].focus();
      });
      b.addEventListener("paste", function (e) {
        var t = (e.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, n);
        if (!t) return;
        e.preventDefault();
        t.split("").forEach(function (c, j) { boxes[j].value = c; });
        (boxes[t.length] || boxes[n - 1]).focus();
        fill();
      });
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
