"""
Salamu za kiotomatiki kwenye kidirisha cha tovuti (hatua 5 ya tawk.to).

Mmiliki anaandika hadi salamu 5. Kila moja ina:
  • `text`  — maneno yanayojitokeza juu ya kitufe cha chat,
  • `delay` — sekunde mgeni akae kwenye ukurasa kabla haijaonekana,
  • `url`   — (hiari) ionekane tu kwenye kurasa ambazo anwani yake ina
              maneno haya, mfano "bei" au "/contact",
  • `who`   — wote, wageni wapya tu, au wanaorudi tu.

Kidirisha (browser) ndicho kinachochagua salamu ya kwanza inayolingana na
ukurasa, na kuionyesha mara moja kwa kila kipindi. Mgeni akiibonyeza,
kidirisha kinafunguka na salamu hiyo inakuwa ujumbe wa kwanza wa bot
(inahifadhiwa kwenye mazungumzo ili mmiliki na AI waione). Server
inakubali tu maneno yaliyo kwenye orodha ya mmiliki, ili mtu asiweze
kuweka ujumbe wa "bot" anaoutaka kwenye mazungumzo.
"""
import json

AI_MODEL = 'trigger'   # `Message.ai_model` ya salamu ya kiotomatiki
MAX_TRIGGERS = 5
MAX_TEXT = 300
MAX_URL = 120
DELAYS = (0, 5, 10, 20, 30, 60, 120)
WHO = ('all', 'new', 'returning')

# Mfano anaopewa mmiliki akibonyeza "Add" mara ya kwanza
SUGGESTED = {
    'sw': 'Habari! 👋 Una swali lolote? Niko hapa kukusaidia.',
    'en': 'Hi there! 👋 Have a question? I am here to help.',
}


def _clean(item):
    """Salamu moja kutoka kwa mmiliki -> dict safi, au (None, kosa)."""
    if not isinstance(item, dict):
        return None, 'Something went wrong. Please reload the page.'
    text = ' '.join(str(item.get('text') or '').split())[:MAX_TEXT]
    if not text:
        return None, 'Each welcome message needs some text.'
    try:
        delay = int(item.get('delay') or 0)
    except (TypeError, ValueError):
        delay = -1
    if delay not in DELAYS:
        return None, 'Pick when the welcome message shows.'
    who = item.get('who') or 'all'
    if who not in WHO:
        return None, 'Pick which visitors see the welcome message.'
    url = ' '.join(str(item.get('url') or '').split())[:MAX_URL]
    return {'on': bool(item.get('on', True)), 'text': text, 'delay': delay,
            'url': url, 'who': who}, ''


def save(bot, raw):
    """
    `raw` ni JSON (string) ya orodha kutoka ukurasa wa Add to Website.
    Inarudisha (orodha, kosa). Kosa ni kwa Kiingereza (portal).
    """
    try:
        items = json.loads(raw or '[]')
    except (TypeError, ValueError):
        return None, 'Something went wrong. Please reload the page.'
    if not isinstance(items, list):
        return None, 'Something went wrong. Please reload the page.'
    if len(items) > MAX_TRIGGERS:
        return None, f'You can have up to {MAX_TRIGGERS} welcome messages.'
    out = []
    for item in items:
        clean, err = _clean(item)
        if err:
            return None, err
        out.append(clean)
    bot.widget_triggers = out
    bot.save(update_fields=['widget_triggers'])
    return out, ''


def all_for(bot):
    """Orodha safi (zilizozimwa pia) kwa ukurasa wa mipangilio."""
    out = []
    for item in (bot.widget_triggers or [])[:MAX_TRIGGERS]:
        clean, err = _clean(item)
        if not err:
            out.append(clean)
    return out


def active(bot):
    """Zilizowashwa tu, kwa kidirisha (bila `on`)."""
    return [{k: t[k] for k in ('text', 'delay', 'url', 'who')}
            for t in all_for(bot) if t['on']]


def accepted_text(bot, text):
    """Maneno haya ni salamu iliyowashwa ya mmiliki? Inarudisha maneno au ''."""
    text = ' '.join(str(text or '').split())
    if not text:
        return ''
    for t in active(bot):
        if t['text'] == text:
            return t['text']
    return ''
