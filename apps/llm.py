"""
AI ya uandishi kwa mfumo mzima wa JamiiTek: Gemini kwanza, Groq akiba.

Gemini (Google) inaandika Kiswahili vizuri zaidi. Sehemu zote zinazoandika
(blog, habari, spotlight, proposals, mikataba, profile/ankara, hosting, digest,
wafanyakazi, rasimu za JamiiBot knowledge, builder) zinapita hapa kupitia
"shims" mbili zinazoiga kiolesura cha Groq walichotumia awali — kwa hiyo kila
faili linabadilika mstari mmoja tu:

    client = llm.client()          # badala ya Groq(api_key=key)
    client.chat.completions.create(model=..., messages=[...], ...)

    r = llm.post(GROQ_URL, headers=..., json=payload, timeout=25)   # badala ya requests.post
    r.status_code, r.json()['choices'][0]['message']['content']

Gemini ikishindwa (kikomo cha bure, mtandao, key haipo) ombi lilelile linaenda
Groq kama zamani. Kuzima Gemini bila deploy: AI_PROVIDER=groq kwenye Render.

Majibu ya JamiiBot kwa wateja (chatbot/ai_engine) na sauti (transcribe) HAYAPITI
hapa — yanabaki Groq (kasi, na model ya kila bot).
"""
import json as _json
import logging
import os

import requests

logger = logging.getLogger(__name__)

GEMINI_BASE = 'https://generativelanguage.googleapis.com/v1beta'
# Desemba 2026: gemini-2.5-* inarudisha 404 kwa key mpya; Google inapendekeza 3.8 Flash.
DEFAULT_GEMINI = 'gemini-3.8-flash'
PRO_GEMINI = 'gemini-3.1-pro-preview'


class LLMError(Exception):
    pass


def _gemini_key():
    from django.conf import settings
    return getattr(settings, 'GEMINI_API_KEY', '') or os.getenv('GEMINI_API_KEY', '')


def _groq_key():
    from django.conf import settings
    return getattr(settings, 'GROQ_API_KEY', '') or os.getenv('GROQ_API_KEY', '')


CHOICE_KEY = 'llm:choice'
CHOICES = [
    ('gemini-flash', 'Gemini Flash', 'Kiswahili bora na haraka — bure (free tier ya Google). Inapendekezwa.'),
    ('gemini-pro', 'Gemini Pro', 'Ubora wa juu zaidi, polepole. Inahitaji billing kwenye Google AI Studio.'),
    ('groq', 'Groq', 'Bure na haraka sana; Kiswahili cha wastani. Kila sehemu inatumia model yake ya Groq.'),
]


def selected():
    """Chaguo la /manage/ai/ ('gemini-flash' | 'gemini-pro' | 'groq'), linashikwa kwenye cache dakika 1."""
    if os.getenv('AI_PROVIDER', '').lower() == 'groq':
        return 'groq'
    from django.core.cache import cache
    try:
        choice = cache.get(CHOICE_KEY)
    except Exception:
        choice = None
    if not choice:
        try:
            from apps.models import AIConfig
            choice = AIConfig.load().choice
        except Exception:   # jedwali bado (migration) n.k.
            choice = 'gemini-flash'
        try:
            cache.set(CHOICE_KEY, choice, 60)
        except Exception:
            pass
    return choice if choice in {c[0] for c in CHOICES} else 'gemini-flash'


def choose(choice):
    """Hifadhi chaguo jipya — linaanza kutumika mara moja kwenye mfumo mzima."""
    from django.core.cache import cache
    from apps.models import AIConfig
    cfg = AIConfig.load()
    cfg.choice = choice
    cfg.save(update_fields=['choice', 'updated_at'])
    try:
        cache.set(CHOICE_KEY, choice, 60)
    except Exception:
        pass


def label(choice):
    return next((name for value, name, _ in CHOICES if value == choice), choice)


def gemini_first():
    return bool(_gemini_key()) and selected() != 'groq'


def flash_model():
    """Model ya Gemini Flash (si Pro) — kwa kazi za haraka kama majibu ya JamiiBot."""
    from django.conf import settings
    return getattr(settings, 'GEMINI_MODEL', '') or os.getenv('GEMINI_MODEL') or DEFAULT_GEMINI


def groq_model():
    return os.getenv('GROQ_MODEL') or 'llama-3.3-70b-versatile'


def any_key():
    return bool(_gemini_key() or _groq_key())


# ── Gemini ──────────────────────────────────────────────────────────

def gemini_chat(messages, max_tokens=1000, temperature=0.5, json_mode=False, timeout=60, model=None,
                api_key=None):
    """OpenAI-style messages -> (maandishi, finish_reason). LLMError kwa kosa (na onyo kwenye /manage).

    api_key: key ya mteja (JamiiBot) badala ya GEMINI_API_KEY ya mfumo — matokeo yake
    hayaathiri onyo la /manage (ni key yake, si ya mfumo).
    """
    try:
        result = _gemini_call(messages, max_tokens, temperature, json_mode, timeout, model, api_key)
    except LLMError as exc:
        if not api_key:
            _record_fail(exc)
        raise
    if not api_key:
        _record_ok()
    return result


def verify_key(api_key, timeout=10):
    """(ok, ujumbe) — inakagua key ya Gemini kwa kuomba orodha ya model (haitumii kikomo cha uandishi)."""
    key = (api_key or '').strip()
    if not key:
        return False, 'Key haijawekwa.'
    try:
        r = requests.get(f'{GEMINI_BASE}/models', params={'key': key}, timeout=timeout)
    except requests.RequestException:
        return True, 'Imehifadhiwa — haikuweza kukaguliwa sasa hivi (mtandao).'
    if r.status_code == 200:
        return True, 'Key imekubaliwa na Google.'
    if r.status_code in (400, 401, 403):
        return False, 'Google imekataa key hii — hakikisha umenakili key nzima (inaanza na AIza).'
    return True, f'Imehifadhiwa — Google ilijibu HTTP {r.status_code}, itajaribiwa tena bot ikijibu.'


MODEL_KEY = 'llm:gemini_model_replacement'


def _models_list(api_key=None):
    try:
        r = requests.get(f'{GEMINI_BASE}/models', params={'key': api_key or _gemini_key()}, timeout=10)
    except requests.RequestException:
        return []
    if r.status_code != 200:
        return []
    return [m['name'].split('/', 1)[-1] for m in r.json().get('models', [])
            if 'generateContent' in m.get('supportedGenerationMethods', [])]


def _version(name):
    import re
    m = re.search(r'gemini-(\d+(?:\.\d+)?)', name)
    return float(m.group(1)) if m else 0.0


def replacement_models(current, error_text='', api_key=None):
    """Model za kujaribu Google ikiondoa model (404): iliyopendekezwa kwenye ujumbe, kisha mpya zaidi ya familia ileile."""
    import re
    out = []
    m = re.search(r'use (?:models/)?(gemini-[\w.\-]+)', error_text or '')
    if m:
        out.append(m.group(1).rstrip('.'))
    family = 'pro' if 'pro' in current else 'flash'
    special = ('tts', 'image', 'audio', 'live', 'embedding', 'thinking', 'exp', 'lite')
    same = [n for n in _models_list(api_key) if family in n and not any(x in n for x in special)]
    same.sort(key=lambda n: ('preview' not in n, _version(n)), reverse=True)
    seen = set()
    return [n for n in out + same if not (n in seen or seen.add(n)) and n != current]


def thinking_config(name):
    """Kiwango cha chini cha "kufikiri" kinachokubalika na model (kasi + tokens chache).

    2.5 Flash: thinkingBudget 0 (zima). Gemini 3+: haiwezi kuzimwa na thinkingBudget 0
    inarudisha 400, kwa hiyo tunatumia thinkingLevel: 'minimal' kwa Lite, 'low' kwa nyingine
    (3.8 Flash na Pro hazikubali 'minimal').
    """
    if _version(name) < 3:
        return None if 'pro' in name else {'thinkingBudget': 0}
    return {'thinkingLevel': 'minimal' if 'lite' in name else 'low'}


def generation_config(name, temperature, max_tokens, json_mode=False, thinking=True):
    config = {'temperature': temperature, 'maxOutputTokens': int(max_tokens or 1000)}
    think = thinking_config(name) if thinking else None
    if 'pro' in name:
        config['maxOutputTokens'] += 2048
    elif think and 'thinkingLevel' in think:
        config['maxOutputTokens'] += 1024   # tokens za kufikiri zinahesabiwa ndani ya kikomo
    if think:
        config['thinkingConfig'] = think
    if json_mode:
        config['responseMimeType'] = 'application/json'
    return config


def resolved_model(wanted=None):
    """Model itakayotumika kweli: mbadala uliokumbukwa baada ya 404, au ile iliyoombwa."""
    from django.core.cache import cache
    wanted = wanted or flash_model()
    try:
        return (cache.get(MODEL_KEY) or {}).get(wanted, wanted)
    except Exception:
        return wanted


def _gemini_call(messages, max_tokens, temperature, json_mode, timeout, wanted=None, api_key=None):
    from django.conf import settings
    from django.core.cache import cache
    if not wanted:
        wanted = (PRO_GEMINI if selected() == 'gemini-pro'
                  else getattr(settings, 'GEMINI_MODEL', '') or os.getenv('GEMINI_MODEL') or DEFAULT_GEMINI)
    try:
        swaps = cache.get(MODEL_KEY) or {}
    except Exception:
        swaps = {}
    model = swaps.get(wanted, wanted)
    system = '\n\n'.join(m['content'] for m in messages if m.get('role') == 'system' and m.get('content'))
    contents = [{'role': 'model' if m.get('role') == 'assistant' else 'user',
                 'parts': [{'text': str(m.get('content') or '')}]}
                for m in messages if m.get('role') != 'system']

    def post(name, thinking=True):
        config = generation_config(name, temperature, max_tokens, json_mode, thinking)
        body = {'contents': contents or [{'role': 'user', 'parts': [{'text': ''}]}], 'generationConfig': config}
        if system:
            body['systemInstruction'] = {'parts': [{'text': system}]}
        try:
            return requests.post(f'{GEMINI_BASE}/models/{name}:generateContent',
                                 params={'key': api_key or _gemini_key()}, json=body, timeout=timeout)
        except requests.RequestException as exc:
            raise LLMError(f'gemini: {type(exc).__name__}') from exc

    current = model
    r = post(current)
    if r.status_code == 400:   # thinkingConfig isiyokubalika kwa model hii -> jaribu bila
        r = post(current, thinking=False)
    tried = {current}
    for _ in range(3):   # model imeondolewa na Google -> jaribu mbadala
        if r.status_code != 404:
            break
        nxt = next((n for n in replacement_models(current, r.text, api_key) if n not in tried), None)
        if not nxt:
            break
        logger.warning('Gemini model %s haipo; najaribu %s', current, nxt)
        tried.add(nxt)
        current = nxt
        r = post(current)
        if r.status_code == 400:
            logger.warning('Gemini %s imekataa ombi (400); najaribu bila thinkingConfig', current)
            r = post(current, thinking=False)
    if r.status_code == 200 and current != model:
        try:
            cache.set(MODEL_KEY, dict(swaps, **{wanted: current}), timeout=7 * 24 * 3600)
        except Exception:
            pass
    if r.status_code != 200:
        raise LLMError(f'gemini HTTP {r.status_code}: {r.text[:200]}')
    data = r.json()
    cands = data.get('candidates') or []
    if not cands:
        raise LLMError(f"gemini: {(data.get('promptFeedback') or {}).get('blockReason', 'no candidates')}")
    parts = (cands[0].get('content') or {}).get('parts') or []
    text = ''.join(p.get('text', '') for p in parts if not p.get('thought')).strip()
    finish = {'MAX_TOKENS': 'length', 'STOP': 'stop'}.get(cands[0].get('finishReason', ''), 'stop')
    if not text:
        raise LLMError(f"gemini empty ({cands[0].get('finishReason', '?')})")
    return text, finish


# ── Hali ya AI: onyo kwenye /manage ───────────────────────────────────
# Inahifadhiwa kwenye cache (Redis/DatabaseCache — inashirikiwa na workers wote).

HEALTH_KEY = 'llm:gemini_health'


def reason(exc):
    """Sababu fupi, inayoeleweka, ya Gemini kushindwa (bila key wala data nyeti)."""
    import re
    text = str(exc)
    low = text.lower()
    m = re.search(r'HTTP (\d{3})', text)
    code = int(m.group(1)) if m else 0
    if code == 429 or 'resource_exhausted' in low or 'quota' in low:
        return 'Kikomo cha bure kimeisha kwa sasa (429)'
    if code in (401, 403) or 'api key' in low or 'api_key' in low:
        return 'GEMINI_API_KEY haikubaliki — angalia Render → Environment'
    if code >= 500:
        return f'Seva za Google zina tatizo kwa sasa ({code})'
    if 'timeout' in low:
        return 'Muda umeisha — Gemini haikujibu'
    if 'connection' in low:
        return 'Mtandao — imeshindwa kuifikia Gemini'
    return text[:200]


def _record_fail(exc):
    from django.core.cache import cache
    from django.utils import timezone
    try:
        now = timezone.now()
        today = timezone.localdate().isoformat()
        old = cache.get(HEALTH_KEY) or {}
        count = old.get('count', 0) + 1 if old.get('day') == today else 1
        cache.set(HEALTH_KEY, {'at': now.isoformat(), 'reason': reason(exc), 'day': today, 'count': count},
                  timeout=24 * 3600)
    except Exception:   # onyo ni taarifa tu — lisizuie uandishi
        logger.exception('llm health record failed')


def _record_ok():
    from django.core.cache import cache
    try:
        if cache.get(HEALTH_KEY):
            cache.delete(HEALTH_KEY)
    except Exception:
        logger.exception('llm health record failed')


def health():
    """None kama Gemini iko sawa; vinginevyo {'level': 'fallback'|'down', 'title', 'reason', 'at', 'count'}."""
    from datetime import datetime
    from django.core.cache import cache
    groq_ok = bool(_groq_key())
    if not any_key():
        return {'level': 'down', 'title': 'Hakuna AI iliyowekwa — AI haiwezi kuandika',
                'reason': 'Weka GEMINI_API_KEY (na GROQ_API_KEY ya akiba) kwenye Render → Environment.',
                'at': None, 'count': 0}
    if selected() == 'groq':
        return None   # Groq imechaguliwa makusudi
    if not _gemini_key():
        return {'level': 'fallback', 'title': 'Gemini haijawekwa — Groq ndiyo inaandika',
                'reason': 'GEMINI_API_KEY haipo kwenye Render → Environment.', 'at': None, 'count': 0}
    try:
        state = cache.get(HEALTH_KEY)
    except Exception:
        state = None
    if not state:
        return None
    try:
        at = datetime.fromisoformat(state['at'])
    except (KeyError, ValueError):
        at = None
    from django.utils import timezone
    count = state.get('count', 0) if state.get('day') == timezone.localdate().isoformat() else 0
    return {'level': 'fallback' if groq_ok else 'down',
            'title': 'Gemini imeshindwa — Groq ndiyo inaandika kwa sasa' if groq_ok
                     else 'Gemini imeshindwa na hakuna Groq ya akiba — AI haiandiki',
            'reason': state.get('reason', ''), 'at': at, 'count': count}


# ── Shim 1: kiolesura cha Groq SDK ──────────────────────────────────

class _Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def _completion(text, finish, model):
    message = _Obj(content=text, role='assistant')
    return _Obj(choices=[_Obj(message=message, finish_reason=finish, index=0)],
                model=model, usage=_Obj(prompt_tokens=0, completion_tokens=0, total_tokens=0))


class _Completions:
    def create(self, model=None, messages=None, max_tokens=None, temperature=0.5,
               response_format=None, timeout=None, **kwargs):
        messages = messages or []
        json_mode = bool(response_format and response_format.get('type') == 'json_object')
        params = dict(model=model, messages=messages, temperature=temperature, **kwargs)
        if max_tokens is not None:
            params['max_tokens'] = max_tokens
        if response_format is not None:
            params['response_format'] = response_format
        if timeout is not None:
            params['timeout'] = timeout

        def via_gemini():
            text, finish = gemini_chat(messages, max_tokens or 1000, temperature,
                                       json_mode=json_mode, timeout=max(timeout or 60, 45))
            return _completion(text, finish, 'gemini')

        def via_groq():
            from groq import Groq
            return Groq(api_key=_groq_key()).chat.completions.create(**params)

        if gemini_first():
            try:
                return via_gemini()
            except LLMError as exc:
                logger.warning('Gemini imeshindwa (%s) — natumia Groq', exc)
            if not _groq_key():
                raise LLMError('Gemini imeshindwa na GROQ_API_KEY haipo')
            return via_groq()
        if not _groq_key():
            if _gemini_key():
                return via_gemini()
            raise LLMError('Hakuna AI iliyowekwa')
        try:
            return via_groq()
        except Exception as exc:   # Groq imechaguliwa lakini imeshindwa -> Gemini akiba
            if not _gemini_key():
                raise
            logger.warning('Groq imeshindwa (%s) — natumia Gemini', exc)
            return via_gemini()


class _Client:
    def __init__(self):
        self.chat = _Obj(completions=_Completions())


def client():
    """Badala ya Groq(api_key=key). None kama hakuna key yoyote."""
    return _Client() if any_key() else None


# ── Shim 2: requests.post kwenda Groq ───────────────────────────────

class _Response:
    def __init__(self, text, model):
        self.status_code = 200
        self._body = {'choices': [{'message': {'role': 'assistant', 'content': text},
                                   'finish_reason': 'stop', 'index': 0}], 'model': model}
        self.text = _json.dumps(self._body)

    def json(self):
        return self._body


def gemini_response(payload, timeout=45):
    """Jibu la Gemini lenye umbo la jibu la Groq (status 200), au None — basi anayeita aende Groq.

        r = llm.gemini_response(payload) or requests.post(GROQ_URL, ...)
    """
    if not (gemini_first() and payload.get('messages')):
        return None
    try:
        fmt = payload.get('response_format') or {}
        text, _ = gemini_chat(payload['messages'], payload.get('max_tokens') or 1000,
                              payload.get('temperature', 0.5),
                              json_mode=fmt.get('type') == 'json_object', timeout=max(timeout or 45, 45))
        return _Response(text, 'gemini')
    except LLMError as exc:
        logger.warning('Gemini imeshindwa (%s) — natumia Groq', exc)
        return None


def post(url, headers=None, json=None, timeout=30, **kwargs):
    """Badala ya requests.post(GROQ_URL, ...). Gemini kwanza; ikishindwa, ombi asili linaenda Groq."""
    payload = json or {}
    if gemini_first() and payload.get('messages'):
        try:
            fmt = payload.get('response_format') or {}
            text, _ = gemini_chat(payload['messages'], payload.get('max_tokens') or 1000,
                                  payload.get('temperature', 0.5),
                                  json_mode=fmt.get('type') == 'json_object', timeout=max(timeout or 30, 45))
            return _Response(text, 'gemini')
        except LLMError as exc:
            logger.warning('Gemini imeshindwa (%s) — natumia Groq', exc)
    r = None
    if _groq_key():
        headers = dict(headers or {})
        headers['Authorization'] = f'Bearer {_groq_key()}'
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=timeout, **kwargs)
        except requests.RequestException:
            if gemini_first() or not _gemini_key():
                raise
        if r is not None and (r.status_code == 200 or gemini_first()):
            return r
    if not gemini_first() and _gemini_key() and payload.get('messages'):
        # Groq imechaguliwa lakini imeshindwa (au haina key) -> Gemini akiba
        try:
            fmt = payload.get('response_format') or {}
            text, _ = gemini_chat(payload['messages'], payload.get('max_tokens') or 1000,
                                  payload.get('temperature', 0.5),
                                  json_mode=fmt.get('type') == 'json_object', timeout=max(timeout or 30, 45))
            return _Response(text, 'gemini')
        except LLMError as exc:
            logger.warning('Gemini (akiba) imeshindwa (%s)', exc)
    if r is not None:
        return r
    r = requests.models.Response()
    r.status_code, r._content = 503, b'{"error": "no AI key"}'
    return r


# ── Jaribio la /manage/ai/ ──────────────────────────────────────────

def test(choice):
    """Jaribio fupi la Kiswahili, bila akiba. (ok, maandishi, sekunde, model halisi)."""
    import time
    msgs = [{'role': 'system', 'content': 'Wewe ni mwandishi wa JamiiTek. Jibu kwa Kiswahili sanifu.'},
            {'role': 'user', 'content': 'Andika sentensi mbili fupi kuhusu faida ya tovuti kwa biashara ndogo.'}]
    started = time.monotonic()
    try:
        if choice == 'groq':
            if not _groq_key():
                return False, 'GROQ_API_KEY haijawekwa kwenye Render → Environment.', 0.0, ''
            from groq import Groq
            model = groq_model()
            resp = Groq(api_key=_groq_key()).chat.completions.create(
                model=model, messages=msgs, max_tokens=300, temperature=0.4, timeout=30)
            text = resp.choices[0].message.content or ''
        else:
            if not _gemini_key():
                return False, 'GEMINI_API_KEY haijawekwa kwenye Render → Environment.', 0.0, ''
            from django.conf import settings
            from django.core.cache import cache
            base = (PRO_GEMINI if choice == 'gemini-pro'
                    else getattr(settings, 'GEMINI_MODEL', '') or os.getenv('GEMINI_MODEL') or DEFAULT_GEMINI)
            text, _ = gemini_chat(msgs, 300, 0.4, timeout=45, model=base)
            try:
                model = (cache.get(MODEL_KEY) or {}).get(base, base)
            except Exception:
                model = base
        return True, text.strip(), round(time.monotonic() - started, 1), model
    except Exception as exc:
        return False, str(exc)[:300], round(time.monotonic() - started, 1), ''
