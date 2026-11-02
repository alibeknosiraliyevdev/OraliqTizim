// Barcha sahifalar uchun umumiy skript (base.html da yuklanadi)
document.addEventListener('DOMContentLoaded', function () {
  'use strict';

  // ---------- Yon panel ----------
  // Telefon (<= 768px): panel ustiga chiqib ochiladi/yopiladi ("open")
  // Kompyuter (> 768px): panel butunlay yashiriladi/ko'rsatiladi ("collapsed"),
  //                      holati brauzerda eslab qolinadi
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
    // Oldingi tanlovni tiklash (faqat kompyuterda)
    if (!isMobile() && readCollapsed()) sidebar.classList.add('collapsed');

    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      if (isMobile()) {
        sidebar.classList.toggle('open');
      } else {
        var now = sidebar.classList.toggle('collapsed');
        writeCollapsed(now);
      }
    });

    // Panelning tashqarisiga bosilsa yoki Esc bosilsa (telefonda) yopiladi
    document.addEventListener('click', function (e) {
      if (!sidebar.contains(e.target)) closeSidebar();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') closeSidebar();
    });
    // Menyudagi havola bosilganda (telefonda) panel yopiladi
    sidebar.querySelectorAll('a').forEach(function (a) {
      a.addEventListener('click', closeSidebar);
    });
  }

  // ---------- Xabarlar (Django messages) 6 soniyadan keyin yo'qoladi ----------
  document.querySelectorAll('.messages li').forEach(function (li) {
    setTimeout(function () {
      li.style.transition = 'opacity .4s';
      li.style.opacity = '0';
      setTimeout(function () { li.remove(); }, 400);
    }, 6000);
  });
});