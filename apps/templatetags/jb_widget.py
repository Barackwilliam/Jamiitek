"""{% jb_widget_v %} — toleo la kidirisha cha JamiiBot (apps/chatbot/webchat.py), kwa ?v= kwenye <script>."""
from django import template

register = template.Library()


@register.simple_tag
def jb_widget_v():
    from apps.chatbot.webchat import WIDGET_VERSION
    return WIDGET_VERSION
