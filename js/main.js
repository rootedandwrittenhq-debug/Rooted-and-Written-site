/* Rooted & Written Studio — site behaviour (no dependencies) */
(function () {
  "use strict";
  var doc = document.documentElement;
  doc.classList.add("js");
  // Trigger the gentle entrance once the first frame has painted
  requestAnimationFrame(function () { requestAnimationFrame(function () { doc.classList.add("is-loaded"); }); });

  /* ---------- Mobile navigation ---------- */
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      nav.classList.toggle("is-open", !open);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("is-open")) {
        toggle.setAttribute("aria-expanded", "false");
        nav.classList.remove("is-open");
        toggle.focus();
      }
    });
  }

  /* ---------- Gentle reveal on scroll ---------- */
  var revealEls = document.querySelectorAll(".reveal, .reveal-stagger");
  if ("IntersectionObserver" in window && revealEls.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -6% 0px", threshold: 0.08 });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("is-visible"); });
  }

  /* ---------- Demo video: plays while in view, unless motion is reduced ---------- */
  var demo = document.querySelector(".demo-video");
  if (demo && "IntersectionObserver" in window && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    var stopped = false, auto = false;
    demo.addEventListener("pause", function () { if (!auto) stopped = true; auto = false; });
    demo.addEventListener("play", function () { stopped = false; });
    new IntersectionObserver(function (entries) {
      if (entries[0].isIntersecting) {
        if (!stopped) { var p = demo.play(); if (p && p.catch) p.catch(function () {}); }
      } else if (!demo.paused) { auto = true; demo.pause(); }
    }, { threshold: 0.4 }).observe(demo);
  }

  /* ---------- Larger previews (Our Work) ---------- */
  document.querySelectorAll(".js-preview").forEach(function (btn) {
    var dlg = document.getElementById(btn.getAttribute("data-preview"));
    if (!dlg || typeof dlg.showModal !== "function") { btn.hidden = true; return; }
    btn.addEventListener("click", function () { dlg.showModal(); });
    var close = dlg.querySelector(".preview-close");
    if (close) close.addEventListener("click", function () { dlg.close(); btn.focus(); });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
  });

  /* ---------- Forms: conditional sections + validation ---------- */
  var forms = document.querySelectorAll("form[data-rw-form]");
  forms.forEach(setupForm);

  function setupForm(form) {
    form.setAttribute("novalidate", "");
    var status = form.querySelector(".form-status");

    // Conditional blocks: data-show-when="fieldName:valueA,valueB"
    var conditionals = form.querySelectorAll("[data-show-when]");
    function updateConditionals() {
      conditionals.forEach(function (block) {
        var rule = block.getAttribute("data-show-when").split(":");
        var field = form.elements[rule[0]];
        var allowed = rule[1].split(",");
        var value = field ? field.value : "";
        var show = allowed.indexOf(value) !== -1;
        block.hidden = !show;
        // Disabled fields are not submitted and are skipped by validation.
        block.querySelectorAll("input, select, textarea").forEach(function (el) {
          el.disabled = !show;
          if (el.hasAttribute("data-required")) el.required = show;
        });
      });
    }
    form.addEventListener("change", function (e) {
      if (e.target && e.target.hasAttribute("data-controls")) {
        // A new service clears any earlier budget choice before the matching options appear
        form.querySelectorAll("[data-reset-on-service]").forEach(function (el) { el.value = ""; clearError(el); });
        updateConditionals();
      }
      clearError(e.target);
    });
    prefill(form);
    updateConditionals();
    prefillPackage(form);

    form.addEventListener("input", function (e) { clearError(e.target); });

    form.addEventListener("submit", function (e) {
      var firstInvalid = validate(form);
      if (firstInvalid) {
        e.preventDefault();
        if (status) {
          status.className = "form-status error";
          status.textContent = "Please review the highlighted fields before submitting.";
        }
        firstInvalid.focus();
        return;
      }
      if (document.body.classList.contains("preview-build")) {
        e.preventDefault();
        if (status) {
          status.className = "form-status";
          status.textContent = "Preview only: nothing was sent. Submissions switch on once the site is deployed to Netlify. ";
          var a = document.createElement("a");
          var act = (form.getAttribute("action") || "/thank-you/").replace(/^\//, "");
          a.href = new URL("../" + act + "index.html", window.location.href).href;
          a.textContent = "See the confirmation page clients will see";
          status.appendChild(a);
        }
        return;
      }
      var btn = form.querySelector('button[type="submit"]');
      if (btn) { btn.disabled = true; btn.textContent = "Sending…"; }
    });
  }

  /* Preselect service/package from links such as /start/?service=website&package=roots */
  function params() {
    try { return new URLSearchParams(window.location.search); } catch (e) { return null; }
  }
  function setSelect(select, value) {
    if (!select || !value) return;
    for (var i = 0; i < select.options.length; i++) {
      if (select.options[i].value === value) { select.value = value; return; }
    }
  }
  function prefill(form) {
    var p = params();
    if (p && form.elements.service && form.elements.service.tagName === "SELECT") setSelect(form.elements.service, p.get("service"));
  }
  function prefillPackage(form) {
    var p = params();
    if (!p || !p.get("package")) return;
    form.querySelectorAll('select[name="preferred_package"]').forEach(function (sel) {
      if (!sel.disabled) setSelect(sel, p.get("package"));
    });
  }

  function validate(form) {
    var first = null;
    var fields = form.querySelectorAll("input, select, textarea");
    var checkedGroups = {};
    fields.forEach(function (el) {
      if (el.disabled || el.type === "hidden" || el.name === "bot-field") return;
      var msg = "";
      if (el.type === "checkbox" && el.hasAttribute("data-group-required")) {
        if (checkedGroups[el.name]) return;
        checkedGroups[el.name] = true;
        var any = form.querySelectorAll('input[name="' + el.name + '"]:checked:not(:disabled)').length > 0;
        if (!any) msg = "Please choose at least one option.";
      } else if (el.type === "radio") {
        if (checkedGroups[el.name] || !el.required) return;
        checkedGroups[el.name] = true;
        if (!form.querySelector('input[name="' + el.name + '"]:checked')) msg = "Please choose an option.";
      } else if (el.type === "checkbox") {
        if (el.required && !el.checked) msg = "Please confirm to continue.";
      } else {
        var v = el.value.trim();
        if (el.required && !v) msg = "This field is required.";
        else if (v && el.type === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v)) msg = "Please enter a valid email address.";
        else if (v && el.type === "url" && !/^https?:\/\/\S+\.\S+/.test(v)) msg = "Please enter a full link beginning with https://";
        else if (v && el.maxLength > 0 && v.length > el.maxLength) msg = "Please shorten this response.";
      }
      if (msg) {
        showError(el, msg);
        if (!first) first = el;
      }
    });
    return first;
  }

  function fieldWrap(el) { return el && el.closest ? el.closest(".field") : null; }

  function showError(el, msg) {
    var wrap = fieldWrap(el);
    if (!wrap) return;
    wrap.classList.add("has-error");
    var err = wrap.querySelector(".field-error");
    if (!err) {
      err = document.createElement("p");
      err.className = "field-error";
      err.id = (el.id || el.name) + "-error";
      wrap.appendChild(err);
    }
    err.textContent = msg;
    el.setAttribute("aria-invalid", "true");
    var described = (el.getAttribute("aria-describedby") || "").split(" ").filter(Boolean);
    if (described.indexOf(err.id) === -1) described.push(err.id);
    el.setAttribute("aria-describedby", described.join(" "));
  }

  function clearError(el) {
    var wrap = fieldWrap(el);
    if (!wrap || !wrap.classList.contains("has-error")) return;
    wrap.classList.remove("has-error");
    var err = wrap.querySelector(".field-error");
    if (err) err.textContent = "";
    wrap.querySelectorAll("[aria-invalid]").forEach(function (f) { f.removeAttribute("aria-invalid"); });
  }
})();

/* Place of Escape archive: "show the full archive" and category filters (only shown with 2+ categories) */
(function () {
  var archive = document.querySelector('.poe-archive');
  if (!archive) return;
  var more = archive.querySelector('.poe-show-more');
  if (more) {
    more.addEventListener('click', function () {
      var open = archive.classList.toggle('is-expanded');
      more.setAttribute('aria-expanded', open ? 'true' : 'false');
      more.textContent = open ? 'Show fewer essays' : 'Show the full archive';
    });
  }
  var buttons = archive.querySelectorAll('.poe-filter');
  buttons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var cat = btn.getAttribute('data-filter');
      buttons.forEach(function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); });
      if (cat) archive.classList.add('is-expanded');
      archive.querySelectorAll('.poe-archive-list li').forEach(function (li) {
        var cats = (li.getAttribute('data-categories') || '').split('|');
        li.hidden = !!cat && cats.indexOf(cat) === -1;
      });
    });
  });
})();
