from django.apps import AppConfig

class ChatbotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.chatbot'
    label = 'chatbot'
    verbose_name = 'JamiiBot ChatBot SaaS'

    def ready(self):
        # Wizard (/chatbot/setup/) inasoma hali ya mteja kutoka RAM; ifutike data ikibadilika
        from . import wizard_state
        wizard_state.connect()
