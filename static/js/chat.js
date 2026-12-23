// The chatbot panel (D-076). Production's CSP allows no inline script, so the
// panel's one bit of behaviour lives here: show that a send is under way, empty
// the question box once it has been sent, and keep the newest message in view.

(function () {
  "use strict";

  function chatForm(elt) {
    if (elt instanceof HTMLFormElement && elt.matches("form[data-chat-form]")) {
      return elt;
    }
    if (elt instanceof HTMLElement && elt.form && elt.form.matches("form[data-chat-form]")) {
      return elt.form;
    }
    return null;
  }

  function setBusy(form, busy) {
    form.dataset.sending = busy ? "true" : "";
    var button = form.querySelector("button[type=submit]");
    if (button) {
      button.disabled = busy;
    }
  }

  document.addEventListener("htmx:beforeRequest", function (event) {
    var form = chatForm(event.detail.elt);
    if (form) {
      setBusy(form, true);
    }
  });

  document.addEventListener("htmx:afterRequest", function (event) {
    var form = chatForm(event.detail.elt);
    if (!form) {
      return;
    }
    setBusy(form, false);
    if (event.detail.successful) {
      form.reset();
    }
  });

  document.addEventListener("htmx:afterSwap", function () {
    var log = document.getElementById("chat-log");
    if (log) {
      log.scrollTop = log.scrollHeight;
    }
  });

  // Enter sends; Shift+Enter starts a new line. A send already in flight is not
  // repeated, so the same question cannot be queued twice by a double press.
  document.addEventListener("keydown", function (event) {
    var box = event.target;
    if (event.key === "Enter" && !event.shiftKey && box instanceof HTMLTextAreaElement &&
        box.form && box.form.matches("form[data-chat-form]")) {
      event.preventDefault();
      if (box.form.dataset.sending === "true") {
        return;
      }
      box.form.requestSubmit();
    }
  });
})();
