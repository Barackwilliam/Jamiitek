"""{% t "English text" %} — tafsiri ya Kiswahili ya dashboard ya JamiiBot (apps/chatbot/i18n.py)."""
from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, text):
    from apps.chatbot.i18n import lang_of, tr
    lang = context.get('jb_lang')
    if lang not in ('en', 'sw'):
        lang = lang_of(context.get('request'))
    return tr(lang, text)
