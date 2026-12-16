"""
Kutekeleza uamuzi wako juu ya kazi.

Hapa ndipo PEKEE ambapo ujumbe wa mfanyakazi unamfikia mteja — na hufika tu
baada ya wewe kukubali (kwenye panel au kwa "OK code" kupitia wILife).

    approve(kazi)   tuma rasimu (email / WhatsApp / FAQ / Facebook), tumia kichwa cha SEO, au weka "imefanyika"
    dismiss(kazi)   achana nayo
    complete(kazi)  umeifanya mwenyewe
"""
import logging
import re

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

from .models import Kazi
from .team import member

logger = logging.getLogger(__name__)


def _digits(phone):
    d = re.sub(r'\D', '', phone or '')
    if d.startswith('0') and len(d) == 10:
        d = '255' + d[1:]
    return d


def wa_link(phone, text=''):
    from urllib.parse import quote
    d = _digits(phone)
    if not d or len(d) > 13:   # LID za WhatsApp si namba za simu
        return ''
    return f'https://wa.me/{d}' + (f'?text={quote(text)}' if text else '')


REPLY_TO = 'info@jamiitek.com'


def _email(kazi):
    # Template ileile ya email zote za wateja (salamu, link zinazobonyezeka, footer ya JamiiTek).
    # Maandishi ni yale uliyoidhinisha, bila kubadilishwa.
    from apps.utils.customer_email import render_customer_email
    _, html = render_customer_email(kazi.subject or kazi.title, kazi.draft)
    from email.utils import parseaddr

    from .team import department
    # Jina la idara kwenye "From" (mf. "JamiiTek Sales Team"), anwani ileile
    # iliyothibitishwa Brevo — kwa hiyo hakuna kinachoweza kukataliwa. Majibu
    # yote ya wateja yanarudi info@jamiitek.com (uamuzi wa mmiliki, 16/12/2026).
    sender = parseaddr(getattr(settings, 'DEFAULT_FROM_EMAIL', '') or '')[1] or 'info@jamiitek.com'
    msg = EmailMultiAlternatives(
        subject=kazi.subject or kazi.title,
        body=kazi.draft,
        from_email=f"JamiiTek {department(kazi.worker, 'en')} <{sender}>",
        to=[kazi.recipient_email],
        reply_to=[REPLY_TO],
    )
    msg.attach_alternative(html, 'text/html')
    msg.send(fail_silently=False)
    return f'Email imetumwa kwa {kazi.recipient_email}.'


def _whatsapp(kazi):
    """
    Kupitia JamiiBot ya JamiiTek (bridge). Kama bridge haipo, rudisha link
    ya wa.me ili utume mwenyewe kwa kubonyeza mara moja.
    """
    from apps.chatbot import bridge
    from apps.chatbot.models import Conversation, Message

    from .ibrahimu import bots

    conv = None
    if kazi.ref.startswith('conv:'):
        conv = Conversation.objects.filter(pk=kazi.ref.split(':', 1)[1]).select_related('bot').first()
    bot = conv.bot if conv else bots().first()

    if bot and bridge.is_configured():
        handler = bridge.BaileysHandler(bot)
        jid = (conv.metadata or {}).get('jid') if conv else None
        res = handler.send_text(_digits(kazi.recipient_phone) or kazi.recipient_phone,
                                kazi.draft, jid=jid)
        if res.get('success'):
            if conv:
                Message.objects.create(conversation=conv, role='assistant', content=kazi.draft)
            return True, f'WhatsApp imetumwa kwa {kazi.recipient_name or kazi.recipient_phone}.'
        logger.warning('[wafanyakazi] WhatsApp #%s haikufika: %s', kazi.pk, res.get('error'))

    link = wa_link(kazi.recipient_phone, kazi.draft)
    if link:
        return False, f'Tuma mwenyewe kwa WhatsApp: {link}'
    return False, 'WhatsApp haipatikani kwa sasa na namba si ya kawaida — mjibu kupitia JamiiBot.'


def _faq(kazi):
    from apps.chatbot import knowledge
    from apps.chatbot.models import KnowledgeGap

    gap = KnowledgeGap.objects.filter(pk=kazi.ref.split(':', 1)[1]).select_related('bot').first()
    if not gap:
        raise ValueError('swali hilo halipo tena')
    knowledge.approve(gap, kazi.draft)
    return f'Jibu limeongezwa kwenye FAQ za {gap.bot.bot_name} — bot sasa inajua.'


@transaction.atomic
def approve(kazi_id, draft=None, photo=None):
    """
    Rudisha (ok, ujumbe). Imefungwa ili OK mbili za haraka zisitume mara mbili.
    `photo` ni picha ya hiari kwa post ya Grace (Facebook); bila picha post inatoka kama maandishi.
    """
    kazi = Kazi.objects.select_for_update().filter(pk=kazi_id).first()
    if kazi is None:
        return False, 'Kazi hiyo haipo.'
    if not kazi.is_live:
        return False, f'Kazi hii tayari: {kazi.get_status_display()}.'
    if draft is not None and draft.strip():
        before = kazi.draft
        kazi.draft = draft.strip()
        kazi.save(update_fields=['draft', 'updated_at'])
        try:
            from .mhakiki import record_edit
            record_edit(kazi, before, kazi.draft)   # timu inajifunza kutoka marekebisho yako
        except Exception:
            logger.exception('[wafanyakazi] somo la kazi #%s', kazi.pk)

    try:
        if kazi.channel == 'email' and kazi.recipient_email and kazi.draft:
            message = _email(kazi)
            kazi.close(Kazi.SENT, message)
            return True, message
        if kazi.channel == 'whatsapp' and kazi.draft:
            sent, message = _whatsapp(kazi)
            kazi.close(Kazi.SENT if sent else Kazi.DONE, message)
            return True, message
        if kazi.channel == 'faq' and kazi.draft:
            message = _faq(kazi)
            kazi.close(Kazi.DONE, message)
            return True, message
        if kazi.channel == 'social' and kazi.draft:
            from . import facebook
            if facebook.is_configured():
                if photo is not None:
                    post_id, photo_id = facebook.publish_photo(kazi.draft, kazi.link, photo)
                    message = 'Imechapishwa kwenye Facebook ya JamiiTek pamoja na picha.'
                else:
                    post_id, photo_id = facebook.publish(kazi.draft, kazi.link), ''
                    message = 'Imechapishwa kwenye Facebook ya JamiiTek.'
                if post_id:
                    message += f' https://www.facebook.com/{post_id}'
                message += ' ' + _instagram(kazi, photo_id)
                kazi.close(Kazi.SENT, message)
                return True, message
        if kazi.channel == 'fbcomment' and kazi.draft:
            from . import facebook
            facebook.reply(kazi.ref.split(':', 1)[1], kazi.draft)
            message = f'Jibu limewekwa chini ya comment ya {kazi.recipient_name or "mtu"} Facebook.'
            kazi.close(Kazi.SENT, message)
            return True, message
        if kazi.channel == 'seo' and kazi.draft:
            from .seo import apply
            message = apply(kazi) or ('Ukurasa huu una kichwa kwenye code — weka kichwa na '
                                      'maelezo haya kwenye template yake.')
            kazi.close(Kazi.DONE, message)
            return True, message
    except Exception as exc:
        logger.exception('[wafanyakazi] kutekeleza kazi #%s', kazi.pk)
        hint = ' Ichapishe mwenyewe, kisha bonyeza "Nimeifanya".' if kazi.channel in ('social', 'fbcomment') else ''
        kazi.result = f'Imeshindikana: {exc}.{hint}'[:400]
        kazi.save(update_fields=['result', 'updated_at'])
        return False, kazi.result

    message = 'Imewekwa kuwa imefanyika.'
    kazi.close(Kazi.DONE, message)
    return True, message


def _instagram(kazi, photo_id):
    """
    Baada ya Facebook kufanikiwa: post yenye picha inawekwa pia Instagram.
    Instagram ikishindwa, Facebook haiguswi — unaambiwa uiweke mwenyewe kwa simu.
    """
    from . import facebook
    if not photo_id:
        cover = _blog_cover(kazi)
        if not cover:
            return 'Instagram inahitaji picha, kwa hiyo post hii haikwenda Instagram.'
    try:
        if not photo_id:
            # Kionjo cha makala bila picha yako: jalada la makala linatumika Instagram
            photo_id = facebook.upload_hidden_photo(facebook.cover_jpeg(cover))
        account = facebook.instagram_account()
        if not account:
            return 'Instagram haijaunganishwa na ukurasa wa Facebook, kwa hiyo haikwenda Instagram.'
        facebook.instagram_publish(account, kazi.draft, facebook.photo_url(photo_id))
        return 'Na Instagram pia.'
    except facebook.FacebookError as exc:
        logger.warning('[wafanyakazi] Instagram kazi #%s: %s', kazi.pk, exc)
        return f'Instagram haikufanikiwa ({exc}) — iweke mwenyewe kwa simu.'


def _blog_cover(kazi):
    """Link ya jalada la makala kwa post ya Grace inayohusu makala ya blog, au ''."""
    if not kazi.ref.startswith('blog:'):
        return ''
    from apps.models import BlogPost
    post = BlogPost.objects.filter(pk=kazi.ref.split(':', 1)[1]).only('cover_image').first()
    return (post.cover_image or '').strip() if post else ''


def dismiss(kazi_id, reason='Umeachana nayo.'):
    kazi = Kazi.objects.filter(pk=kazi_id).first()
    if kazi is None:
        return False, 'Kazi hiyo haipo.'
    if not kazi.is_live:
        return False, f'Kazi hii tayari: {kazi.get_status_display()}.'
    kazi.close(Kazi.DISMISSED, reason)
    return True, 'Kazi imeachwa.'


def complete(kazi_id):
    kazi = Kazi.objects.filter(pk=kazi_id).first()
    if kazi is None:
        return False, 'Kazi hiyo haipo.'
    if not kazi.is_live:
        return False, f'Kazi hii tayari: {kazi.get_status_display()}.'
    kazi.close(Kazi.DONE, 'Umeifanya mwenyewe.')
    return True, 'Imewekwa kuwa imekamilika.'
