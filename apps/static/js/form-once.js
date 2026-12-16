/* Fomu inatumwa mara moja tu, na kitufe kinaonyesha kinafanya kazi
 * (kurasa za login / kujisajili zisizo na interaction.js).
 *
 * KWA NINI: Des 15 2026 mteja alibonyeza "Sign in" mara mbili kwenye simu.
 * Kitufe hakikuonyesha chochote, kwa hiyo alibonyeza tena. Ombi la kwanza
 * lilimwingiza (login inabadilisha CSRF token), la pili likabeba token ya
 * zamani na kurudisha "Forbidden (403) CSRF verification failed".
 *
 * Kitufe kinapata spinner + maandishi ya `data-jt-wait` (au "Please wait…")
 * papo hapo. Kurudi nyuma (bfcache) kunakirudisha kama kilivyokuwa.
 */
(function () {
  var css = document.createElement('style');
  css.textContent =
    '.jt-once{pointer-events:none;cursor:progress;opacity:.8}' +
    '.jt-once .jt-spin{display:inline-block;width:15px;height:15px;margin-right:9px;vertical-align:-2px;' +
    'border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:jt-once-spin .6s linear infinite}' +
    '@keyframes jt-once-spin{to{transform:rotate(360deg)}}' +
    '@media(prefers-reduced-motion:reduce){.jt-once .jt-spin{animation-duration:1.6s}}';
  document.head.appendChild(css);

  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!(form instanceof HTMLFormElement) || form.hasAttribute('data-jt-skip')) return;
    if (form.hasAttribute('data-jt-sent')) { e.preventDefault(); return; }
    form.setAttribute('data-jt-sent', '');
    var btn = e.submitter || form.querySelector('[type="submit"]');
    if (!btn || btn.tagName !== 'BUTTON') return;
    btn._jtHtml = btn.innerHTML;
    if (btn.offsetWidth) btn.style.minWidth = btn.offsetWidth + 'px';
    btn.classList.add('jt-once');
    btn.setAttribute('aria-busy', 'true');
    btn.setAttribute('aria-disabled', 'true');
    var label = btn.getAttribute('data-jt-wait') || 'Please wait…';
    btn.innerHTML = '<span class="jt-spin" aria-hidden="true"></span>';
    btn.appendChild(document.createTextNode(label));
  }, true);

  window.addEventListener('pageshow', function (e) {
    if (!e.persisted) return;
    document.querySelectorAll('form[data-jt-sent]').forEach(function (form) {
      form.removeAttribute('data-jt-sent');
      form.querySelectorAll('.jt-once').forEach(function (btn) {
        if (btn._jtHtml !== undefined) btn.innerHTML = btn._jtHtml;
        btn.classList.remove('jt-once');
        btn.removeAttribute('aria-busy');
        btn.removeAttribute('aria-disabled');
        btn.style.minWidth = '';
      });
    });
  });
})();
