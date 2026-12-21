/* Nuvont Capital: loading screen, phone menu, principles slider and the enquiry form.
   No external requests, no tracking, no storage beyond one session flag. */
(function () {
  "use strict";

  var root = document.documentElement;

  /* ---------- Loading counter and flash screen (Figma: "loading screen", "flash screen") ---------- */
  function runIntro() {
    var intro = document.getElementById("intro");
    if (!intro || !root.classList.contains("intro-on")) { return; }
    var fill = intro.querySelector(".intro-fill");
    var count = document.getElementById("intro-n");
    var finished = false;

    function finish() {
      if (finished) { return; }
      finished = true;
      try { window.sessionStorage.setItem("nuvont-intro", "1"); } catch (error) { /* ignore */ }
      intro.classList.add("is-leaving");
      window.setTimeout(function () { root.classList.remove("intro-on"); }, 450);
    }

    var duration = 1500;
    var start = null;
    function tick(now) {
      if (start === null) { start = now; }
      var t = Math.min(1, (now - start) / duration);
      var eased = 1 - Math.pow(1 - t, 2);
      var value = Math.round(eased * 100);
      count.textContent = String(value);
      fill.style.height = value + "%";
      count.parentNode.classList.toggle("is-over", value >= 14);
      if (t < 1) {
        window.requestAnimationFrame(tick);
      } else {
        intro.classList.add("is-flash");
        window.setTimeout(finish, 900);
      }
    }
    window.requestAnimationFrame(tick);
    window.setTimeout(finish, 6000); // safety net
  }

  /* ---------- Phone menu ---------- */
  function setupMenu() {
    var button = document.querySelector(".menu-button");
    var nav = document.getElementById("site-nav");
    var close = document.querySelector(".menu-close");
    if (!button || !nav || !close) { return; }

    function isOpen() { return root.classList.contains("menu-open"); }
    function open() {
      root.classList.add("menu-open");
      button.setAttribute("aria-expanded", "true");
      close.focus();
    }
    function shut(returnFocus) {
      root.classList.remove("menu-open");
      button.setAttribute("aria-expanded", "false");
      if (returnFocus) { button.focus(); }
    }

    button.addEventListener("click", function () { if (isOpen()) { shut(true); } else { open(); } });
    close.addEventListener("click", function () { shut(true); });
    document.addEventListener("keydown", function (event) {
      if (!isOpen()) { return; }
      if (event.key === "Escape") { shut(true); return; }
      if (event.key === "Tab") {
        var items = nav.querySelectorAll("a[href], button");
        if (!items.length) { return; }
        var first = items[0];
        var last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    });
    document.addEventListener("click", function (event) {
      if (isOpen() && !nav.contains(event.target) && !button.contains(event.target)) { shut(false); }
    });
    window.addEventListener("resize", function () {
      if (isOpen() && window.innerWidth > 820) { shut(false); }
    });
  }

  /* ---------- Principles slider (Figma: Our Principles, Step 01 to 05) ---------- */
  function setupSlider() {
    var slider = document.querySelector("[data-slider]");
    var dotsBox = document.querySelector("[data-dots]");
    if (!slider) { return; }
    var slides = Array.prototype.slice.call(slider.querySelectorAll(".slide"));
    var dots = dotsBox ? Array.prototype.slice.call(dotsBox.querySelectorAll(".dot")) : [];
    var prev = slider.querySelector(".slider-prev");
    var next = slider.querySelector(".slider-next");
    var index = 0;
    if (slides.length < 2) { return; }

    function show(target, userAction) {
      index = (target + slides.length) % slides.length;
      slides.forEach(function (slide, i) { slide.hidden = i !== index; });
      slider.classList.toggle("is-first", index === 0);
      dots.forEach(function (dot, i) {
        dot.classList.toggle("is-active", i === index);
        if (i === index) { dot.setAttribute("aria-current", "true"); } else { dot.removeAttribute("aria-current"); }
      });
      if (userAction) { slider.querySelector(".slides").setAttribute("aria-live", "polite"); }
    }

    prev.addEventListener("click", function () { show(index - 1, true); });
    next.addEventListener("click", function () { show(index + 1, true); });
    dots.forEach(function (dot, i) { dot.addEventListener("click", function () { show(i, true); }); });
    slider.setAttribute("tabindex", "0");
    slider.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") { event.preventDefault(); show(index - 1, true); }
      if (event.key === "ArrowRight") { event.preventDefault(); show(index + 1, true); }
    });

    var startX = null;
    slider.addEventListener("pointerdown", function (event) { if (event.pointerType === "touch") { startX = event.clientX; } });
    slider.addEventListener("pointerup", function (event) {
      if (startX === null) { return; }
      var dx = event.clientX - startX;
      startX = null;
      if (Math.abs(dx) > 40) { show(index + (dx < 0 ? 1 : -1), true); }
    });
    slider.addEventListener("pointercancel", function () { startX = null; });
    show(0, false);
  }

  /* ---------- Enquiry form ----------
     With a sheet address (data-endpoint on the form) the enquiry is sent to the company's own Google Sheet
     and a thank-you message replaces the form. Without one, the form only opens a pre-filled email. */
  function setupSheetEnquiry(form, endpoint) {
    var button = form.querySelector("button[type=submit]");
    var errorBox = form.querySelector("[data-error]");
    var thanks = document.querySelector("[data-thanks]");
    var note = document.getElementById("form-note");
    var sending = false;
    button.disabled = false;

    function showThanks() {
      form.reset();
      form.hidden = true;
      if (note) { note.hidden = true; }
      thanks.hidden = false;
      thanks.focus();
      thanks.scrollIntoView({ block: "center" });
    }

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (sending) { return; }
      errorBox.hidden = true;
      var data = new URLSearchParams();
      Array.prototype.forEach.call(form.elements, function (field) {
        if (field.name) { data.append(field.name, field.value.trim()); }
      });
      /* The hidden extra field is for robots. A person never sees it, so if it has text we send nothing. */
      if (data.get("hp_extra")) { showThanks(); return; }
      sending = true;
      button.disabled = true;
      button.textContent = "Sending";
      fetch(endpoint, { method: "POST", mode: "no-cors", body: data }).then(showThanks, function () {
        sending = false;
        button.disabled = false;
        button.textContent = "Submit";
        errorBox.hidden = false;
      });
    });
  }

  function setupEnquiry() {
    var form = document.querySelector("[data-enquiry]");
    if (!form) { return; }
    var endpoint = form.getAttribute("data-endpoint");
    if (endpoint) { setupSheetEnquiry(form, endpoint); return; }
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var address = (form.getAttribute("action") || "").replace(/^mailto:/i, "");
      var lines = [];
      Array.prototype.forEach.call(form.elements, function (field) {
        if (field.name && field.value) { lines.push(field.name + ": " + field.value.trim()); }
      });
      var url = "mailto:" + address +
        "?subject=" + encodeURIComponent("Enquiry from the Nuvont Capital website") +
        "&body=" + encodeURIComponent(lines.join("\r\n"));
      window.location.href = url;
    });
  }

  /* The message box grows with what is typed, so it keeps the single-line look from the design. */
  function setupAutosize() {
    var box = document.querySelector(".enquiry textarea");
    if (!box) { return; }
    function fit() { box.style.height = "auto"; box.style.height = Math.max(33, box.scrollHeight) + "px"; }
    box.addEventListener("input", fit);
  }

  function start() {
    setupAutosize();
    runIntro();
    setupMenu();
    setupSlider();
    setupEnquiry();
  }

  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
}());
