/* ============================================================
   JamiiBot portal — kubadilisha ukurasa bila kupakia upya
   ============================================================

   Kila kubonyeza kwenye dashibodi kulikuwa kunapakia ukurasa mzima:
   HTML yote, CSS, Bootstrap, Font Awesome, kisha kuchora kila kitu
   upya. Hii inachukua sehemu inayobadilika tu (.jt-main, kichwa cha
   juu, menyu ya pembeni) na kuibadilisha mahali pake. Ukurasa
   unaofuata unapakuliwa hata kabla ya kubonyeza (kipanya kikikaa juu
   ya link au kidole kikigusa).

   Mazungumzo moja (conversation) yanafunguka kwenye dirisha juu ya
   ukurasa (popup) kwa link zenye data-jt-modal.

   HAKUNA MAKTABA. Kikishindwa kwa sababu yoyote, kinarudi kwenye
   urambazaji wa kawaida — hakuna kitu kinachovunjika.

   Kinga:
   - Kurasa za kuingia/kutoka, setup, kuunganisha WhatsApp (QR
     inayojirudia) na kupakua faili hupakiwa kawaida.
   - Link au fomu yenye data-jt-full au data-jt-skip hupakiwa kawaida.
   - Script za ukurasa zinaendeshwa ndani ya { } ili `const` ile ile
     isilete kosa ukirudi kwenye ukurasa uliotembelea.

   Panel ya staff (/manage/) inatumia faili hili hili: .jt-main yake ina
   data-jt-scope (njia zinazoshughulikiwa), data-jt-full (njia zinazopakiwa
   kawaida) na data-jt-instant. Kwa instant, ukurasa uliokwisha kufunguliwa
   unaonyeshwa PAPO HAPO kutoka kumbukumbu ya browser, kisha nakala mpya
   inaletwa nyuma na kubadilishwa kimya kimya kama kuna tofauti (na hujaanza
   kuandika kwenye fomu).
   ============================================================ */

(function () {
  'use strict';

  var main = document.querySelector('.jt-main');
  if (!main || !window.fetch || !window.DOMParser || !history.pushState) return;

  function re(attr, fallback) {
    var v = main.getAttribute(attr);
    try { return v ? new RegExp(v, 'i') : fallback; } catch (_) { return fallback; }
  }
  var SCOPE = re('data-jt-scope', /^\/chatbot\//);
  // Kurasa zinazopakiwa kawaida (zina kazi zao maalum au zinapakua faili)
  var FILES = /export|download|\/pdf|\.(pdf|csv|xlsx?|docx?|zip)(\?|$)/i;
  var FULL = re('data-jt-full', /\/chatbot\/(login|logout|register|setup|connect|webhook|widget|web|simulate|bridge)\b/i);
  // Ukurasa uliokwisha kuonekana unaonyeshwa papo hapo, mpya inaletwa nyuma
  var INSTANT = main.hasAttribute('data-jt-instant');
  var SEEN_TTL = 10 * 60 * 1000, SEEN_MAX = 40;
  var seen = {};            // url -> {t, html}: kurasa zilizokwisha kuonyeshwa
  var typed = false;        // umeandika kwenye fomu ya ukurasa huu?
  // GET zenye athari hazipakuliwi mapema (sawa na interaction.js)
  var UNSAFE = /logout|signout|delete|remove|destroy|toggle|suspend|activate|deactivat|disconnect|cancel|reset|approve|reject|verify|resend|restart|clear|purge|pay|checkout|resume|seed|pause|action=/i;
  var TTL = 15000;          // ukurasa uliopakuliwa mapema unatumika ndani ya sekunde 15
  var HOVER = 65;           // ms kipanya kikae juu ya link kabla ya kupakua mapema

  // Ukurasa uliofunguliwa kawaida ukiwa wa kazi maalum (mf. QR ya
  // WhatsApp inayojiuliza kila sekunde 5), hatuuachi kwa kubadilisha
  // sehemu tu — timer zake zingeendelea. Unaondoka kwa njia ya kawaida.
  var off = FULL.test(location.pathname) || FILES.test(location.pathname);

  var cache = {};           // url -> {t, p}
  var navId = 0;
  var pageTimers = [];
  var pageListeners = [];
  var recording = false;
  var loaded = {};
  var modal = null, modalPushed = false;
  var shown = location.pathname + location.search;
  var going = null;         // {url, my, p}: urambazaji unaoendelea sasa
  var pressed = null;       // link/kitufe kilichobonyezwa (kinaonyesha "inafungua")
  var dimT = null;
  var lastInput = 0;        // mara ya mwisho mtu aligusa/kubonyeza (ms)
  var down = false;         // kidole/kipanya kimebonyeza sasa hivi

  Array.prototype.forEach.call(document.scripts, function (s) {
    if (s.src) loaded[s.src] = 1;
  });

  // ── Kufuatilia timer na listener za script za ukurasa ───
  // Ukurasa ukiondoka, setInterval na listener zake kwenye document /
  // window zinaondolewa pia — vinginevyo zingeendelea kujikusanya.
  var nativeSetInterval = window.setInterval;
  window.setInterval = function () {
    var id = nativeSetInterval.apply(window, arguments);
    if (recording) pageTimers.push(id);
    return id;
  };

  [window, document].forEach(function (target) {
    var add = target.addEventListener;
    target.addEventListener = function (type, fn, opts) {
      if (recording) {
        // Ukurasa umeshapakia: DOMContentLoaded / load haitatokea tena,
        // kwa hiyo kazi yake inaendeshwa mara moja.
        if (type === 'DOMContentLoaded' || type === 'load') {
          setTimeout(function () {
            try {
              if (typeof fn === 'function') fn.call(target, new Event(type));
              else if (fn && fn.handleEvent) fn.handleEvent(new Event(type));
            } catch (err) { setTimeout(function () { throw err; }); }
          });
          return;
        }
        pageListeners.push([target, type, fn, opts]);
      }
      return add.call(this, type, fn, opts);
    };
  });

  function cleanup() {
    pageTimers.forEach(function (id) { clearInterval(id); });
    pageTimers = [];
    pageListeners.forEach(function (l) { l[0].removeEventListener(l[1], l[2], l[3]); });
    pageListeners = [];
  }

  // ── Uamuzi: tunashughulikia link hii? ───────────────────

  function inScope(u) {
    return u.origin === location.origin && SCOPE.test(u.pathname)
      && !FULL.test(u.pathname + u.search) && !FILES.test(u.pathname + u.search);
  }

  function handles(a) {
    if (off || !a || !a.href) return false;
    if ((a.target && a.target !== '_self') || a.hasAttribute('download')
        || a.hasAttribute('data-jt-full') || a.hasAttribute('data-jt-skip')) return false;
    var raw = a.getAttribute('href') || '';
    if (raw.charAt(0) === '#' || /^(javascript|mailto|tel):/i.test(raw)) return false;
    var u;
    try { u = new URL(a.href, location.href); } catch (_) { return false; }
    if (!inScope(u)) return false;
    // Link ya sehemu ndani ya ukurasa huu huu — browser inashughulikia
    if (u.hash && u.pathname === location.pathname && u.search === location.search) return false;
    return true;
  }

  function formTarget(form, submitter) {
    if (off || !form || form.hasAttribute('data-jt-full') || form.hasAttribute('data-jt-skip')) return null;
    if (form.target && form.target !== '_self') return null;
    var method = ((submitter && submitter.getAttribute('formmethod'))
      || form.getAttribute('method') || 'get').toLowerCase();
    if (method !== 'get' && method !== 'post') return null;
    var action = (submitter && submitter.getAttribute('formaction'))
      || form.getAttribute('action') || location.href;
    var u;
    try { u = new URL(action, location.href); } catch (_) { return null; }
    if (!inScope(u)) return null;
    return { url: u, method: method };
  }

  // ── Kupakua ─────────────────────────────────────────────

  function request(url, opts) {
    return fetch(url, {
      method: opts.method || 'GET',
      body: opts.body,
      credentials: 'same-origin',
      redirect: 'follow',
      // Bila hii Chrome inapanga maombi ya URL ile ile mstari mmoja (cache
      // lock): kubonyeza mara 3 = kusubiri maombi 3 moja baada ya jingine.
      cache: 'no-store',
    }).then(function (r) {
      var ct = r.headers.get('content-type') || '';
      if (ct.indexOf('text/html') === -1) {
        return { kind: 'file', response: r, url: r.url || url };
      }
      return r.text().then(function (html) {
        return { kind: 'html', html: html, url: r.url || url, redirected: r.redirected };
      });
    });
  }

  function remember(url, html) {
    if (!INSTANT) return;
    url = url.split('#')[0];
    seen[url] = { t: Date.now(), html: html };
    var keys = Object.keys(seen);
    if (keys.length > SEEN_MAX) {
      keys.sort(function (a, b) { return seen[a].t - seen[b].t; });
      delete seen[keys[0]];
    }
  }

  function recall(url) {
    var s = INSTANT && seen[url.split('#')[0]];
    return s && Date.now() - s.t < SEEN_TTL ? s.html : null;
  }

  function take(url) {
    url = url.split('#')[0];
    var c = cache[url];
    delete cache[url];
    if (c && Date.now() - c.t < TTL) return c.p;
    return null;
  }

  function prefetch(a) {
    if (!handles(a)) return false;
    var u = new URL(a.href, location.href);
    u.hash = '';
    var url = u.href;
    if (UNSAFE.test(u.pathname + u.search)) return true;
    if (u.pathname + u.search === shown && !modal) return true;
    var c = cache[url];
    if (c && Date.now() - c.t < TTL) return true;
    var p = request(url, {});
    p.catch(function () { delete cache[url]; });
    cache[url] = { t: Date.now(), p: p };
    return true;
  }

  // ── Kubadilisha ukurasa ─────────────────────────────────

  function parse(html) {
    return new DOMParser().parseFromString(html, 'text/html');
  }

  // Inabadilisha nodes zilizopo kati ya alama mbili (mf. CSS ya ukurasa)
  function swapRange(aId, bId, doc) {
    var a = document.getElementById(aId), b = document.getElementById(bId);
    var na = doc.getElementById(aId), nb = doc.getElementById(bId);
    if (!a || !b || !na || !nb) return [];
    while (a.nextSibling && a.nextSibling !== b) a.parentNode.removeChild(a.nextSibling);
    var added = [];
    for (var n = na.nextSibling; n && n !== nb; n = n.nextSibling) {
      var c = document.importNode(n, true);
      b.parentNode.insertBefore(c, b);
      added.push(c);
    }
    return added;
  }

  function scriptsIn(nodes) {
    var out = [];
    nodes.forEach(function (n) {
      if (n.nodeType !== 1) return;
      if (n.tagName === 'SCRIPT') out.push(n);
      else Array.prototype.push.apply(out, n.querySelectorAll('script'));
    });
    return out;
  }

  function isJs(s) {
    var t = (s.getAttribute('type') || '').toLowerCase();
    return !t || t === 'module' || /javascript|ecmascript/.test(t);
  }

  // Script zilizowekwa kwa innerHTML haziendeshwi na browser.
  // Tunaziendesha moja moja, kwa mpangilio, kama ukurasa ungefanya.
  function runScripts(list) {
    var i = 0;
    function next() {
      while (i < list.length) {
        var old = list[i++];
        if (!old.parentNode || !isJs(old)) continue;
        var s = document.createElement('script');
        Array.prototype.forEach.call(old.attributes, function (at) {
          s.setAttribute(at.name, at.value);
        });
        if (old.src) {
          if (loaded[old.src]) continue;
          loaded[old.src] = 1;
          s.async = false;
          return new Promise(function (done) {
            var t = setTimeout(done, 8000);
            s.onload = s.onerror = function () { clearTimeout(t); done(); };
            old.parentNode.replaceChild(s, old);
          }).then(next);
        }
        var code = old.textContent;
        // { } inafanya const/let za ukurasa ziwe za ukurasa huo tu.
        // `function` ndani yake bado zinaonekana kwa onclick="…".
        s.textContent = (s.type === 'module') ? code : '{\n' + code + '\n}';
        recording = true;
        try { old.parentNode.replaceChild(s, old); }
        finally { recording = false; }
      }
      return Promise.resolve();
    }
    return next();
  }

  function fadeMessages(root) {
    setTimeout(function () {
      (root || document).querySelectorAll('.jt-msg').forEach(function (m) {
        m.style.transition = 'opacity .5s';
        m.style.opacity = '0';
        setTimeout(function () { m.remove(); }, 500);
      });
    }, 5000);
  }

  function replaceInner(sel, doc) {
    var cur = document.querySelector(sel), nu = doc.querySelector(sel);
    if (cur && nu) cur.innerHTML = nu.innerHTML;
  }

  function saveScroll() {
    var st = history.state || {};
    var copy = {};
    for (var k in st) copy[k] = st[k];
    copy.jt = 1;
    copy.y = window.scrollY;
    try { history.replaceState(copy, ''); } catch (_) { /* hali kubwa mno */ }
  }

  function swap(doc, url, how) {
    var nm = doc.querySelector('.jt-main');
    if (!nm) return false;
    cleanup();
    closeModal(false);
    if (how.hash) url = url.split('#')[0] + how.hash;
    if (how.push) {
      saveScroll();
      if (url !== location.href) history.pushState({ jt: 1, y: 0 }, '', url);
      else history.replaceState({ jt: 1, y: 0 }, '', url);
    }
    document.title = doc.title;
    if (!how.quiet) {
      // Nakala mpya ya kimya haigusi kichwa wala menyu: kidole kinaweza kuwa
      // juu ya kitufe chake wakati huo, na mbofyo ungepotea.
      replaceInner('.jt-topbar', doc);
      replaceInner('#jtSb', doc);
      replaceInner('#jtTabs', doc);   // vichupo vya chini (simu)
    }
    typed = false;
    var css = swapRange('jtCssA', 'jtCssB', doc);
    main.innerHTML = nm.innerHTML;
    var js = swapRange('jtJsA', 'jtJsB', doc);
    var u = new URL(url, location.href);
    shown = u.pathname + u.search;
    if (typeof window.closeSb === 'function') { try { window.closeSb(); } catch (_) { /* */ } }
    var anchor = how.hash && document.getElementById(how.hash.slice(1));
    if (anchor && anchor.scrollIntoView) anchor.scrollIntoView();
    else window.scrollTo(0, how.y || 0);
    if (!how.quiet) { try { main.focus({ preventScroll: true }); } catch (_) { /* */ } }
    fadeMessages(main);
    runScripts(scriptsIn(css).concat(scriptsIn([main]), scriptsIn(js))).then(function () {
      document.dispatchEvent(new CustomEvent('jt:page', { detail: { url: url, doc: doc } }));
    });
    return true;
  }

  // ── Dalili ya kubonyeza ─────────────────────────────────
  // Papo hapo: link/kitufe kinapata .jt-going (CSS: kinafifia na kuzunguka).
  // Baada ya 150ms bila jibu: sehemu kuu inafifia (html.jt-wait). Mbofyo
  // haupotei bila mtu kujua.
  function press(el) {
    unpress();
    if (el && el.classList) { el.classList.add('jt-going'); pressed = el; }
    clearTimeout(dimT);
    dimT = setTimeout(function () { document.documentElement.classList.add('jt-wait'); }, 150);
  }

  function unpress() {
    clearTimeout(dimT);
    document.documentElement.classList.remove('jt-wait');
    if (pressed) { pressed.classList.remove('jt-going'); pressed = null; }
  }

  function done(el) {
    unpress();
    if (window.jt) {
      window.jt.progress.done();
      if (el) window.jt.done(el);
    }
    // base.html inaondoa hali ya "inapakia" (sehemu kuu iliyofifia)
    document.dispatchEvent(new CustomEvent('jt:done'));
  }

  // Fomu iliyorudi bila kubadilisha ukurasa (mtandao ulikatika) inaachiwa
  function release(form) {
    if (!form) return;
    form.removeAttribute('data-jt-sent');
    form.querySelectorAll('[data-jt-busy],[aria-busy]').forEach(function (b) {
      if (window.jt) window.jt.done(b);
    });
  }

  function notice(text) {
    var box = main.querySelector('.jt-msgs');
    if (!box) {
      box = document.createElement('div');
      box.className = 'jt-msgs';
      main.insertBefore(box, main.firstChild);
    }
    var m = document.createElement('div');
    m.className = 'jt-msg jt-msg-error';
    m.textContent = text;
    box.appendChild(m);
    fadeMessages(box);
  }

  function saveFile(res) {
    var cd = res.response.headers.get('content-disposition') || '';
    var name = (/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd) || [])[1] || 'download';
    return res.response.blob().then(function (b) {
      var a = document.createElement('a');
      a.href = URL.createObjectURL(b);
      a.download = decodeURIComponent(name);
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    });
  }

  // Nakala mpya ya ukurasa ulioonyeshwa kutoka kumbukumbu: inabadilishwa
  // kimya kimya kama ni tofauti, ila kama umeanza kuandika kwenye fomu.
  function refresh(url, my) {
    request(url, {}).then(function (res) {
      if (my !== navId || res.kind !== 'html') return;
      var old = seen[url.split('#')[0]];
      remember(res.url, res.html);
      if (typed || (old && old.html === res.html)) return;
      var tries = 0;
      (function apply() {
        if (my !== navId || typed) return;
        // Kidole/kipanya kiko juu ya kitu sasa hivi: tunasubiri kimalize.
        // Kubadilisha ukurasa kati ya kugusa na kuachia ndiko kulikokuwa
        // kunapoteza mibofyo.
        if ((down || Date.now() - lastInput < 700) && tries++ < 20) { setTimeout(apply, 400); return; }
        var doc = parse(res.html), nm = doc.querySelector('.jt-main');
        if (!nm || nm.innerHTML === main.innerHTML) return;
        swap(doc, res.url, { push: false, y: window.scrollY, quiet: true });
      })();
    }).catch(function () { /* nakala iliyopo inabaki */ });
  }

  function go(url, how) {
    var post = how.method === 'POST';
    var bare = url.split('#')[0];
    // Kubonyeza tena link ile ile wakati inafunguka hakuanzishi ombi jipya
    // (zamani kila mbofyo ulifuta uliotangulia na kuanza upya).
    if (!post && going && going.url === bare && going.my === navId) {
      press(how.el || pressed);
      return going.p;
    }
    var my = ++navId;
    press(how.el);
    if (post) { cache = {}; seen = {}; }
    var quick = !post && how.instant !== false && recall(url);
    if (quick) {
      var qd = parse(quick);
      // Taarifa za zamani ("Imehifadhiwa") hazirudishwi
      Array.prototype.forEach.call(qd.querySelectorAll('.jt-msgs'), function (m) { m.remove(); });
      if (swap(qd, url, { push: how.push !== false, y: how.y, hash: url.indexOf('#') > -1 ? url.slice(url.indexOf('#')) : '' })) {
        done(how.el);
        refresh(url, my);
        return Promise.resolve();
      }
    }
    var p = post ? request(url, how) : (take(url) || request(url, {}));
    var out = p.then(function (res) {
      if (my !== navId) return;
      if (res.kind === 'file') {
        if (!post) { off = true; location.href = url; return; }
        return saveFile(res).then(function () { release(how.form); done(how.el); });
      }
      var doc = parse(res.html);
      var hash = url.indexOf('#') > -1 ? url.slice(url.indexOf('#')) : '';
      if (swap(doc, res.url, { push: how.push !== false, y: how.y, hash: hash })) {
        if (!post || !res.redirected || res.url) remember(res.url, res.html);
        done(how.el);
        return;
      }
      // Jibu si la dashibodi (mf. muda wa kuingia umeisha → login)
      off = true;
      if (!post || res.redirected) { location.href = res.url; return; }
      document.open(); document.write(res.html); document.close();
    }).catch(function () {
      if (my !== navId) return;
      if (!post) { off = true; location.href = url; return; }
      release(how.form);
      done(how.el);
      notice('Network problem. Nothing changed on this page, please try again.');
    });
    if (!post) {
      going = { url: bare, my: my, p: out };
      out.then(function () { if (going && going.my === my) going = null; });
    }
    return out;
  }

  // ── Dirisha (popup) ─────────────────────────────────────

  function buildModal() {
    var m = document.createElement('div');
    m.id = 'jtModal';
    m.className = 'jt-modal';
    m.setAttribute('role', 'dialog');
    m.setAttribute('aria-modal', 'true');
    m.innerHTML = '<div class="jt-modal-box"><button type="button" class="jt-modal-x" aria-label="Close">' +
      '<i class="fas fa-xmark"></i></button><div class="jt-modal-body"></div></div>';
    m.addEventListener('click', function (e) {
      if (e.target === m || (e.target.closest && e.target.closest('.jt-modal-x'))) dismissModal();
    });
    document.body.appendChild(m);
    return m;
  }

  function dismissModal() {
    if (!modal) return;
    if (modalPushed) history.back();   // popstate inafunga dirisha
    else closeModal(true);
  }

  function closeModal(restoreScroll) {
    if (!modal) return;
    var m = document.getElementById('jtModal');
    if (m) {
      m.classList.remove('on');
      m.querySelector('.jt-modal-body').innerHTML = '';
    }
    document.body.style.overflow = '';
    modal = null;
    modalPushed = false;
    if (restoreScroll === true) document.dispatchEvent(new CustomEvent('jt:modal-closed'));
  }

  function openModal(url, el, push) {
    var my = ++navId;
    var m = document.getElementById('jtModal') || buildModal();
    var body = m.querySelector('.jt-modal-body');
    body.innerHTML = '<div class="jt-modal-wait"><span></span></div>';
    m.classList.add('on');
    document.body.style.overflow = 'hidden';
    modal = url;
    return (take(url) || request(url, {})).then(function (res) {
      if (my !== navId || modal !== url) return;
      var nm = res.kind === 'html' && parse(res.html).querySelector('.jt-main');
      if (!nm) { closeModal(false); off = true; location.href = url; return; }
      body.innerHTML = nm.innerHTML;
      if (push !== false) {
        saveScroll();
        history.pushState({ jt: 1, modal: 1 }, '', res.url);
        modalPushed = true;
      } else {
        modalPushed = !!(history.state && history.state.modal);
      }
      runScripts(scriptsIn([body]));
      fadeMessages(body);
      var x = m.querySelector('.jt-modal-x');
      if (x) { try { x.focus({ preventScroll: true }); } catch (_) { /* */ } }
      done(el);
    }).catch(function () {
      if (my !== navId) return;
      closeModal(false);
      off = true;
      location.href = url;
    });
  }

  // ── Matukio ─────────────────────────────────────────────

  document.addEventListener('click', function (e) {
    if (off || e.defaultPrevented || e.button !== 0
        || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest('a[href]');
    if (!handles(a)) return;
    e.preventDefault();
    var u = new URL(a.href, location.href);
    if (a.hasAttribute('data-jt-modal') && !modal) {
      openModal(u.href, a);
      return;
    }
    go(u.href, { push: true, el: a });
  });

  document.addEventListener('submit', function (e) {
    if (off || e.defaultPrevented) return;
    var form = e.target;
    if (!(form instanceof HTMLFormElement)) return;
    var s = e.submitter || null;
    var t = formTarget(form, s);
    if (!t) return;
    // interaction.js inatofautisha "jt-fast imechukua fomu" na
    // "confirm() imeghairiwa" (zote mbili ni defaultPrevented)
    e._jtFast = true;
    e.preventDefault();
    var fd;
    try { fd = new FormData(form, s); } catch (_) {
      fd = new FormData(form);
      if (s && s.name) fd.append(s.name, s.value || '');
    }
    if (t.method === 'get') {
      var q = new URLSearchParams();
      fd.forEach(function (v, k) { if (typeof v === 'string') q.append(k, v); });
      t.url.search = q.toString();
      go(t.url.href, { push: true, el: s });
      return;
    }
    go(t.url.href, { push: true, method: 'POST', body: fd, form: form, el: s });
  });

  function touched() { lastInput = Date.now(); }
  document.addEventListener('pointerdown', function () { down = true; touched(); }, true);
  ['pointerup', 'pointercancel'].forEach(function (t) {
    document.addEventListener(t, function () { down = false; touched(); }, true);
  });
  document.addEventListener('keydown', touched, true);

  // Ukianza kuandika, nakala mpya haibadilishi ukurasa (usipoteze ulichoandika)
  document.addEventListener('input', function (e) {
    if (main.contains(e.target)) typed = true;
  }, true);

  var hoverT = null;
  document.addEventListener('mouseover', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a || off) return;
    clearTimeout(hoverT);
    hoverT = setTimeout(function () { prefetch(a); }, HOVER);
  }, { passive: true });
  document.addEventListener('mouseout', function () { clearTimeout(hoverT); }, { passive: true });
  document.addEventListener('touchstart', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (a && !off) prefetch(a);
  }, { passive: true });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && modal) dismissModal();
  });

  window.addEventListener('popstate', function (e) {
    if (off) return;
    var st = e.state || {};
    var here = location.pathname + location.search;
    if (modal) {
      closeModal(true);
      if (here === shown) return;
    }
    if (st.modal && here !== shown) {
      // Mbele tena kwenye mazungumzo: yanafunguliwa kama ukurasa kamili
      go(location.href, { push: false, y: 0 });
      return;
    }
    if (here === shown) return;
    go(location.href, { push: false, y: st.y || 0 });
  });

  if (!off) {
    try {
      history.replaceState({ jt: 1, y: window.scrollY }, '');
      if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
    } catch (_) { /* */ }
    main.setAttribute('tabindex', '-1');
  }

  // interaction.js inauliza hapa kabla ya kuonyesha skrini nzima ya
  // "Loading" au kupakua mapema kwa njia yake.
  window.jtFast = {
    handles: function (a) { return handles(a); },
    handlesForm: function (f, s) { return !!formTarget(f, s); },
    prefetch: function (a) { return !off && prefetch(a); },
  };
})();
