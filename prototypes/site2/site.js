/* MaaserMart prototype site — shared behaviour.
   Every block is guarded, so one file can load on every page.
   In the app this behaviour moves to static/js/*.js loaded with defer,
   because the CSP allows no inline script. */
(function () {
  var root = document.documentElement;
  var nav = document.querySelector('.nav');
  var search = document.querySelector('.search');

  /* Measure the bar so pinned things below it (search, filters head, the
     charity page's aside) never overlap when the bar wraps. */
  function measure() {
    if (!nav) return;
    root.style.setProperty('--nav-h', nav.offsetHeight + 'px');
    if (search) {
      var hidden = search.classList.contains('is-hidden');
      root.style.setProperty('--search-h', hidden ? '0px' : search.offsetHeight + 'px');
    }
  }

  if (search) {
    var last = window.scrollY;
    var queued = false;

    var update = function () {
      var y = window.scrollY;
      if (y < 120) {
        search.classList.remove('is-hidden');
      } else if (y > last + 4) {
        search.classList.add('is-hidden');
      } else if (y < last - 4) {
        search.classList.remove('is-hidden');
      }
      search.classList.toggle('is-stuck', y > 120);
      measure();
      last = y;
      queued = false;
    };

    window.addEventListener('scroll', function () {
      if (!queued) {
        queued = true;
        window.requestAnimationFrame(update);
      }
    }, { passive: true });
  }

  window.addEventListener('resize', measure);
  measure();

  /* Listing filter tree: one control opens or closes all seven groups. */
  var groups = Array.prototype.slice.call(document.querySelectorAll('.filters__group'));
  var master = document.querySelector('[data-toggle-all]');
  if (groups.length && master) {
    var syncMaster = function () {
      var everyOpen = groups.every(function (g) { return g.open; });
      master.textContent = everyOpen ? 'Collapse all' : 'Expand all';
    };
    master.addEventListener('click', function () {
      var openThem = !groups.every(function (g) { return g.open; });
      groups.forEach(function (g) { g.open = openThem; });
      syncMaster();
      measure();
    });
    groups.forEach(function (g) {
      g.addEventListener('toggle', function () { syncMaster(); measure(); });
    });
    syncMaster();
  }

  /* Charity page: the review form's summary says Cancel while it is open. */
  var review = document.querySelector('.review-open');
  if (review) {
    var summary = review.querySelector('summary');
    var label = summary.textContent;
    review.addEventListener('toggle', function () {
      summary.textContent = review.open ? 'Cancel' : label;
    });
  }

  /* Password fields: the eye button shows or hides what was typed. */
  Array.prototype.forEach.call(document.querySelectorAll('.password__toggle'), function (button) {
    var input = button.parentNode.querySelector('input');
    var show = button.querySelector('[data-icon="show"]');
    var hide = button.querySelector('[data-icon="hide"]');
    if (!input) return;
    button.hidden = false;
    button.addEventListener('click', function () {
      var visible = input.type === 'text';
      input.type = visible ? 'password' : 'text';
      button.setAttribute('aria-pressed', String(!visible));
      button.setAttribute('aria-label', visible ? 'Show password' : 'Hide password');
      if (show) show.hidden = !visible;
      if (hide) hide.hidden = visible;
    });
  });

  /* Signup code: six boxes for one code. Without JavaScript the single code
     field would be the whole form; with it the boxes take over. */
  var codeForm = document.querySelector('[data-code-form]');
  if (codeForm) {
    var codeBoxes = codeForm.querySelector('.code');
    var singleField = codeForm.querySelector('[data-code-field]');
    if (codeBoxes && singleField) {
      var length = parseInt(codeBoxes.getAttribute('data-length'), 10) || 6;
      var hidden = document.createElement('input');
      hidden.type = 'hidden';
      hidden.name = 'code';
      hidden.value = '';
      codeForm.appendChild(hidden);
      singleField.hidden = true;
      codeBoxes.hidden = false;
      for (var i = 0; i < length; i++) {
        var box = document.createElement('input');
        box.className = 'code__box';
        box.inputMode = 'numeric';
        box.maxLength = 1;
        box.setAttribute('aria-label', 'Digit ' + (i + 1) + ' of ' + length);
        box.addEventListener('input', function () {
          if (this.value) {
            var next = this.nextElementSibling;
            if (next) next.focus();
          }
          hidden.value = Array.prototype.map.call(
            codeBoxes.querySelectorAll('.code__box'),
            function (b) { return b.value; }
          ).join('');
        });
        codeBoxes.appendChild(box);
      }
      var first = codeBoxes.querySelector('.code__box');
      if (first) first.focus();
    }
  }
})();
