// =====================================================
// ACME Plumbing — script.js
// Mobile nav, smooth scroll offset, form handling, year
// =====================================================

(function () {
  'use strict';

  // --- Current year in footer ---
  var yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = new Date().getFullYear();

  // --- Mobile nav toggle ---
  var nav = document.querySelector('.nav');
  var toggle = nav && nav.querySelector('.nav__toggle');
  var menu = nav && nav.querySelector('#primary-menu');

  if (toggle && menu) {
    toggle.addEventListener('click', function () {
      var isOpen = nav.getAttribute('data-open') === 'true';
      nav.setAttribute('data-open', String(!isOpen));
      toggle.setAttribute('aria-expanded', String(!isOpen));
    });

    // Close menu when any nav link is clicked (mobile)
    menu.addEventListener('click', function (e) {
      var target = e.target;
      if (target && target.tagName === 'A') {
        nav.setAttribute('data-open', 'false');
        toggle.setAttribute('aria-expanded', 'false');
      }
    });
  }

  // --- Close mobile nav on Escape ---
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && nav && nav.getAttribute('data-open') === 'true') {
      nav.setAttribute('data-open', 'false');
      if (toggle) toggle.setAttribute('aria-expanded', 'false');
    }
  });

  // --- FAQ: keep only one open at a time (progressive enhancement) ---
  var faqItems = document.querySelectorAll('.faq__item');
  faqItems.forEach(function (item) {
    item.addEventListener('toggle', function () {
      if (item.open) {
        faqItems.forEach(function (other) {
          if (other !== item) other.open = false;
        });
      }
    });
  });

  // --- Contact form: client-side validation + fake submit ---
  var form = document.querySelector('.contact__form');
  if (form) {
    var note = form.querySelector('.contact__form-note');

    form.addEventListener('submit', function (e) {
      e.preventDefault();

      var name  = form.querySelector('#name');
      var phone = form.querySelector('#phone');
      var email = form.querySelector('#email');

      // Clear prior state
      [name, phone, email].forEach(function (f) {
        if (f) f.setAttribute('aria-invalid', 'false');
      });

      var errors = [];
      if (!name.value.trim())  { errors.push('Please enter your name.');  name.setAttribute('aria-invalid', 'true'); }
      if (!phone.value.trim()) { errors.push('Please enter your phone.'); phone.setAttribute('aria-invalid', 'true'); }
      if (email.value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value)) {
        errors.push('Please enter a valid email.');
        email.setAttribute('aria-invalid', 'true');
      }

      if (errors.length) {
        note.textContent = errors[0];
        note.setAttribute('data-status', 'error');
        return;
      }

      // TODO: Replace with real submission (Formspree, Netlify Forms, API, etc.)
      note.textContent = 'Thanks! We received your request and will reach out shortly.';
      note.setAttribute('data-status', 'success');
      form.reset();
    });
  }
})();
