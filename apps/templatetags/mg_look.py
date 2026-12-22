"""
Kichujio cha muonekano wa panel ya staff (/manage/).

Vigezo vya rangi vya JamiiBot (`chatbot/portal/_look_vars.css`) vinaandikwa kwa
`html{...}`. Kwenye panel muundo wa asili lazima ubaki kama ulivyo, kwa hiyo
kila kichaguzi kinapewa `:not([data-design=asili])`: vigezo vinafanya kazi tu
ukichagua Studio, Pro au Bold.
"""
import re

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_HTML = re.compile(r'(?<![\w-])html(?=[\s{\[:,])')


@register.filter
def mg_scope(css):
    return mark_safe(_HTML.sub('html:not([data-design=asili])', str(css)))
