"""Hesabu nyingi kwa safari MOJA ya database.

Database iko Supabase (Stockholm) na seva iko Render (Oregon): kila swali ni
safari ya ~0.15s. Ripoti ya JamiiBot ilikuwa na maswali 11 ya `aggregate`
(sekunde 2.2+), dashboard maswali 9.

Hapa kila hesabu ni subquery ndogo ndani ya SELECT moja:

    SELECT (SELECT COUNT(id) FROM conversation WHERE ...) AS convs,
           (SELECT COUNT(id) FROM message WHERE ...)      AS msgs, ...
    FROM chatbot_botconfig WHERE id = <bot>

Inafanya kazi sawa kwenye Postgres na SQLite (majaribio).
"""
from django.db.models import F, Func, IntegerField, Subquery


def count(qs, distinct=None):
    """COUNT ya queryset hii, kama kipande cha `fetch`."""
    if distinct:
        fn = Func(F(distinct), function='COUNT', template='%(function)s(DISTINCT %(expressions)s)',
                  output_field=IntegerField())
    else:
        fn = Func(F('pk'), function='COUNT', output_field=IntegerField())
    return Subquery(qs.order_by().annotate(_n=fn).values('_n')[:1], output_field=IntegerField())


def total(qs, field):
    """SUM ya `field` (None kama hakuna safu), kama kipande cha `fetch`."""
    out = qs.model._meta.get_field(field)
    fn = Func(F(field), function='SUM', output_field=out)
    return Subquery(qs.order_by().annotate(_n=fn).values('_n')[:1], output_field=out)


def fetch(bot, **parts):
    """{jina: thamani} ya vipande vyote — swali moja la database."""
    from .models import BotConfig
    names = {f'_jb_{k}': v for k, v in parts.items()}
    row = BotConfig.objects.filter(pk=bot.pk).annotate(**names).values(*names).first() or {}
    return {k: row.get(f'_jb_{k}') for k in parts}
