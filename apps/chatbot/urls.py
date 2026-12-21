from django.urls import path
from . import views
from . import webchat
from . import shop_views
from .gates import requires
from . import portal_extra_views as extra
from .portal_extra_views import owner_only

urlpatterns = [
    # ── Auth ──
    path('register/',  views.chatbot_register, name='chatbot_register'),
    path('login/',     views.chatbot_login,    name='chatbot_login'),
    path('logout/',    views.chatbot_logout,   name='chatbot_logout'),
    path('lang/<str:lang>/', extra.chatbot_language, name='chatbot_language'),

    # ── Setup Wizard ──
    path('setup/', views.chatbot_setup_wizard,   # wahudumu wanazuiwa ndani ya view (GET bila swali)
         name='chatbot_setup_wizard'),

    # ── Portal ──
    path('dashboard/',                          views.chatbot_dashboard,           name='chatbot_dashboard'),
    path('config/',                             owner_only(views.chatbot_config),              name='chatbot_config'),
    path('pause/',                              owner_only(views.chatbot_pause),               name='chatbot_pause'),

    # ── Maarifa ya bot ──
    path('knowledge/',                   views.chatbot_knowledge,        name='chatbot_knowledge'),
    path('knowledge/<int:gap_id>/',      views.chatbot_knowledge_action, name='chatbot_knowledge_action'),
    path('knowledge/source/<int:doc_id>/', views.chatbot_document_action, name='chatbot_document_action'),

    # ── Duka: bidhaa, oda, malipo (shop.py + shop_views.py) ──
    path('shop/',                        requires('catalog')(shop_views.chatbot_shop),          name='chatbot_shop'),
    path('shop/settings/',               owner_only(requires('catalog')(shop_views.chatbot_shop_settings)), name='chatbot_shop_settings'),
    path('shop/payment/',                owner_only(requires('catalog')(shop_views.chatbot_payment_method)), name='chatbot_payment_method'),
    path('shop/product/',                requires('catalog')(shop_views.chatbot_product_save),  name='chatbot_product_save'),
    path('orders/',                      requires('catalog')(shop_views.chatbot_orders),        name='chatbot_orders'),
    path('orders/export/',               requires('catalog')(shop_views.chatbot_orders_export), name='chatbot_orders_export'),
    path('orders/<int:order_id>/',       requires('catalog')(shop_views.chatbot_order_status),  name='chatbot_order_status'),

    # ── Mteja anajiunganisha mwenyewe ──
    path('connect/',        requires('whatsapp')(views.chatbot_connect),        name='chatbot_connect'),
    path('connect/qr/',     requires('whatsapp')(views.chatbot_connect_qr),     name='chatbot_connect_qr'),
    path('connect/action/', requires('whatsapp')(views.chatbot_connect_action), name='chatbot_connect_action'),

    # ── Weka bot kwenye tovuti ya mteja (maelekezo + link) ──
    path('website/',        views.chatbot_website,        name='chatbot_website'),

    # ── Demo seed (jaza demo data kwa mbonyezo mmoja) ──
    path('seed-demo/',      views.chatbot_seed_demo,      name='chatbot_seed_demo'),
    path('conversations/',                      views.chatbot_conversations,       name='chatbot_conversations'),
    # Conversation.id ni UUID, si int. Ikiwa <int:>, ukurasa wa dashboard
    # unaanguka kwa NoReverseMatch mara tu bot inapopata mazungumzo ya
    # kwanza — yaani kwa kila mteja halisi.
    path('conversations/delete/',               extra.chatbot_conversations_delete, name='chatbot_conversations_delete'),
    path('conversations/<uuid:conv_id>/',       views.chatbot_conversation_detail, name='chatbot_conversation_detail'),
    path('conversations/<uuid:conv_id>/resume/', views.chatbot_resume,          name='chatbot_resume'),
    path('conversations/<uuid:conv_id>/reply/',  views.chatbot_conversation_reply,    name='chatbot_conversation_reply'),
    path('conversations/<uuid:conv_id>/messages/', views.chatbot_conversation_messages, name='chatbot_conversation_messages'),
    path('conversations/<uuid:conv_id>/contact/',  views.chatbot_conversation_contact,  name='chatbot_conversation_contact'),
    path('tickets/',                               requires('tickets')(views.chatbot_tickets),               name='chatbot_tickets'),
    path('tickets/<int:number>/',                  requires('tickets')(views.chatbot_ticket_action),         name='chatbot_ticket_action'),
    path('visitors/',                              requires('visitors')(views.chatbot_visitors),              name='chatbot_visitors'),
    path('visitors/delete/',                       requires('visitors')(extra.chatbot_visitors_delete), name='chatbot_visitors_delete'),
    path('visitors/<str:key>/invite/',             requires('visitors')(views.chatbot_visitor_invite),        name='chatbot_visitor_invite'),
    path('contacts/',                              requires('contacts')(views.chatbot_contacts),              name='chatbot_contacts'),
    path('deals/',                                 requires('deals')(views.chatbot_deals),                 name='chatbot_deals'),
    path('deals/<int:deal_id>/',                   requires('deals')(views.chatbot_deal_action),           name='chatbot_deal_action'),
    path('reports/',                               requires('reports')(views.chatbot_reports),               name='chatbot_reports'),
    path('conversations/quick-replies/',           requires('quick_replies')(views.chatbot_quick_replies),         name='chatbot_quick_replies'),
    path('billing/',                            owner_only(views.chatbot_billing),             name='chatbot_billing'),

    # ── Chat ya website (embeddable widget) ──
    # <script src="/chatbot/widget/<BOT_ID>.js"> -> kitufe kinachoelea
    path('widget/<uuid:bot_id>.js', webchat.web_widget_js, name='web_widget_js'),
    path('web/<uuid:bot_id>/',      webchat.web_chat,      name='web_chat'),
    path('web/<uuid:bot_id>/poll/', webchat.web_poll,      name='web_poll'),
    path('web/<uuid:bot_id>/rate/', webchat.web_rate,      name='web_rate'),
    path('web/<uuid:bot_id>/seen/', webchat.web_seen,      name='web_seen'),
    path('web/<uuid:bot_id>/gone/', webchat.web_gone,      name='web_gone'),
    path('web/<uuid:bot_id>/clear/', webchat.web_clear,    name='web_clear'),
    path('live/',                   views.chatbot_live,    name='chatbot_live'),
    path('c/<uuid:bot_id>/',        webchat.web_direct,    name='web_direct'),
    path('website/settings/', owner_only(views.chatbot_widget_settings), name='chatbot_widget_settings'),
    path('website/triggers/', owner_only(views.chatbot_widget_triggers), name='chatbot_widget_triggers'),
    path('appointments/', requires('appointments')(extra.chatbot_appointments), name='chatbot_appointments'),
    path('bots/',         extra.chatbot_bots,                                    name='chatbot_bots'),
    path('team/',         requires('team')(extra.chatbot_team),                  name='chatbot_team'),
    path('website/icon/', owner_only(requires('custom_icon')(views.chatbot_widget_icon)), name='chatbot_widget_icon'),

    # ── Baileys bridge ──
    path('webhook/baileys/', views.baileys_webhook, name='baileys_webhook'),
    path('bridge/sessions/', views.bridge_session_list, name='bridge_session_list'),

    # ── Webhook ya Meta (legacy — haitumiki tena) ──
    path('webhook/', views.whatsapp_webhook_global, name='whatsapp_webhook_global'),

    # ── Legacy per-bot webhook ──
    path('webhook/<uuid:bot_id>/', views.whatsapp_webhook, name='whatsapp_webhook'),

    # ── Simulate / Test (staff only) ──
    path('simulate/<uuid:bot_id>/', views.simulate_message, name='chatbot_simulate'),
]

# ── Legal ──
from django.urls import path as _p
urlpatterns += [
    _p('privacy-policy/', views.privacy_policy, name='privacy_policy'),
]