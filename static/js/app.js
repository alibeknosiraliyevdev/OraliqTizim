document.addEventListener('DOMContentLoaded', function () {
  'use strict';

  // ---------- Yon panel ----------
  var btn = document.getElementById('menu-toggle');
  var sidebar = document.getElementById('sidebar');
  var KEY = 'sidebar_collapsed';

  function isMobile() { return window.matchMedia('(max-width: 768px)').matches; }
  function closeSidebar() { if (sidebar) sidebar.classList.remove('open'); }
  function readCollapsed() {
    try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; }
  }
  function writeCollapsed(v) {
    try { localStorage.setItem(KEY, v ? '1' : '0'); } catch (e) {}
  }

  if (btn && sidebar) {
    if (!isMobile() && readCollapsed()) sidebar.classList.add('collapsed');

    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      if (isMobile()) {
        sidebar.classList.toggle('open');
      } else {
        writeCollapsed(sidebar.classList.toggle('collapsed'));
      }
    });

    sidebar.querySelectorAll('a').forEach(function (a) {
      a.addEventListener('click', closeSidebar);
    });
  }

  // ---------- Foydalanuvchi menyusi ----------
  var userBtn = document.getElementById('user-btn');
  var dropdown = document.getElementById('user-dropdown');

  function closeMenu() {
    if (dropdown) dropdown.hidden = true;
    if (userBtn) userBtn.setAttribute('aria-expanded', 'false');
  }

  if (userBtn && dropdown) {
    userBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      dropdown.hidden = !dropdown.hidden;
      userBtn.setAttribute('aria-expanded', String(!dropdown.hidden));
    });
  }

  // ---------- Tashqariga bosish va Esc ----------
  document.addEventListener('click', function (e) {
    if (sidebar && !sidebar.contains(e.target)) closeSidebar();
    if (dropdown && !dropdown.contains(e.target)) closeMenu();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { closeSidebar(); closeMenu(); }
  });

  // ---------- Django xabarlari 6 soniyadan keyin yo'qoladi ----------
  document.querySelectorAll('.messages li').forEach(function (li) {
    setTimeout(function () {
      li.style.transition = 'opacity .4s';
      li.style.opacity = '0';
      setTimeout(function () { li.remove(); }, 400);
    }, 6000);
  });
});