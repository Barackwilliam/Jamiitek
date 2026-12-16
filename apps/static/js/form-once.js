/* Fomu inatumwa mara moja tu (kurasa za login / kujisajili).
 *
 * KWA NINI: Des 15 2026 mteja alibonyeza "Sign in" mara mbili kwenye simu.
 * Ombi la kwanza lilimwingiza (login inabadilisha CSRF token), la pili
 * likabeba token ya zamani na kurudisha "Forbidden (403) CSRF verification
 * failed". Kurasa hizi hazina interaction.js, kwa hiyo kinga hii ndogo iko
 * hapa. Kurudi nyuma (bfcache) kunafungua fomu tena.
 */
(function () {
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!(form instanceof HTMLFormElement) || form.hasAttribute('data-jt-skip')) return;
    if (form.hasAttribute('data-jt-sent')) { e.preventDefault(); return; }
    form.setAttribute('data-jt-sent', '');
    var btn = form.querySelector('[type="submit"]');
    if (btn) {
      btn.setAttribute('aria-busy', 'true');
      btn.style.opacity = '.65';
      btn.style.pointerEvents = 'none';
    }
  }, true);

  window.addEventListener('pageshow', function (e) {
    if (!e.persisted) return;
    document.querySelectorAll('form[data-jt-sent]').forEach(function (form) {
      form.removeAttribute('data-jt-sent');
      var btn = form.querySelector('[type="submit"]');
      if (btn) {
        btn.removeAttribute('aria-busy');
        btn.style.opacity = '';
        btn.style.pointerEvents = '';
      }
    });
  });
})();
