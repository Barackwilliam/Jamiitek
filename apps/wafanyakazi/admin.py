from django.contrib import admin, messages

from .models import Alama, Kazi, Mradi, Mtihani, Ripoti, Somo, Ukweli


@admin.register(Kazi)
class KaziAdmin(admin.ModelAdmin):
    list_display = ('title', 'worker', 'status', 'priority', 'channel', 'ubora', 'created_at')
    list_filter = ('worker', 'status', 'channel', 'priority')
    search_fields = ('title', 'detail', 'recipient_name', 'recipient_email', 'key')
    readonly_fields = ('created_at', 'updated_at', 'closed_at', 'pushed_at', 'wilife_code',
                       'ubora', 'ukaguzi')


@admin.register(Ripoti)
class RipotiAdmin(admin.ModelAdmin):
    list_display = ('date', 'kind', 'delivered', 'created_at')
    list_filter = ('kind',)


@admin.register(Alama)
class AlamaAdmin(admin.ModelAdmin):
    list_display = ('key', 'value', 'updated_at')


@admin.register(Mtihani)
class MtihaniAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'status', 'finished_at')


def _sync(request):
    from .ukweli import sync_jamiibot
    try:
        n = sync_jamiibot()
    except Exception as exc:  # pragma: no cover - inategemea chatbot
        messages.warning(request, f'Kitabu kimehifadhiwa, ila JamiiBot haikusasishwa: {exc}')
        return
    if n:
        messages.success(request, 'JamiiBot imesasishwa na taarifa hizi.')


@admin.register(Ukweli)
class UkweliAdmin(admin.ModelAdmin):
    """Kitabu kimoja cha ukweli: bei, simu, saa. Timu nzima na JamiiBot vinasoma hapa."""
    list_display = ('jina', 'thamani', 'kundi', 'updated_at')
    list_editable = ('thamani',)
    list_filter = ('kundi',)
    search_fields = ('jina', 'thamani', 'key')
    actions = ['tuma_kwa_jamiibot']

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        _sync(request)

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        if request.method == 'POST' and '_save' in request.POST and not request.POST.get('action'):
            _sync(request)
        return response

    @admin.action(description='Tuma kitabu kwa JamiiBot sasa')
    def tuma_kwa_jamiibot(self, request, queryset):
        _sync(request)


@admin.register(Somo)
class SomoAdmin(admin.ModelAdmin):
    """Masomo kutoka kwa marekebisho yako. Futa somo lisilofaa ili timu isilitumie."""
    list_display = ('worker', 'channel', 'maelekezo', 'created_at')
    list_filter = ('worker', 'channel')
    readonly_fields = ('kazi', 'kabla', 'baada', 'created_at')


@admin.register(Mradi)
class MradiAdmin(admin.ModelAdmin):
    list_display = ('jina', 'mteja', 'status', 'asilimia', 'deadline', 'updated_at')
    list_editable = ('status', 'asilimia')
    list_filter = ('status',)
    search_fields = ('jina', 'mteja', 'simu', 'email')
    readonly_fields = ('proposal', 'created_at', 'updated_at', 'handed_at')
    fieldsets = (
        (None, {'fields': ('jina', 'aina', 'status', 'asilimia', 'deadline', 'live_url')}),
        ('Maendeleo ya wiki (kila Ijumaa mteja anapata ripoti)',
         {'fields': ('kilichofanyika', 'kinachofuata')}),
        ('Mteja', {'fields': ('mteja', 'simu', 'email', 'proposal')}),
        ('Kumbukumbu', {'fields': ('created_at', 'updated_at', 'handed_at')}),
    )
