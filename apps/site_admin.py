# apps/site_admin.py
"""
Admin for the homepage content models.

Register by adding this line to the bottom of apps/admin.py:

    from .site_admin import *   # noqa
"""

from django import forms
from django.contrib import admin
from django.utils.html import format_html

from .site_content import ClientFeedback, HeroSlide, PortfolioItem, Testimonial
from .supabase_widget import SupabaseImageWidget


# ──────────────────────────────────────────────────────────────
# Forms — each gets an upload button with the right crop shape
# ──────────────────────────────────────────────────────────────
class HeroSlideForm(forms.ModelForm):
    class Meta:
        model = HeroSlide
        fields = '__all__'
        widgets = {'image': SupabaseImageWidget(folder='hero')}


class PortfolioItemForm(forms.ModelForm):
    class Meta:
        model = PortfolioItem
        fields = '__all__'
        widgets = {'image': SupabaseImageWidget(folder='portfolio', max_px=1200)}


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = '__all__'
        widgets = {'image': SupabaseImageWidget(folder='testimonials', max_px=320)}


# ──────────────────────────────────────────────────────────────
class OptimizeImagesMixin:
    """Kitendo cha Admin: picha kubwa za Supabase (PNG 300-600KB) → WebP ndogo.

    Ni sawa na `manage.py optimize_images --apply`, lakini kwa safu zilizochaguliwa —
    hakuna haja ya shell ya Render. `save()` (si `.update()`) ili signal ya
    public_cache isafishe ukurasa wa mwanzo. Faili la zamani haliguswi.
    """
    actions = ['optimize_images']

    @admin.action(description='⚡ Optimize images (faster loading)')
    def optimize_images(self, request, queryset):
        from django.contrib import messages
        from . import storage
        from .management.commands.optimize_images import shrink

        if not storage.is_configured():
            self.message_user(request, 'Supabase haijawekwa (SUPABASE_URL / funguo za S3).', level=messages.ERROR)
            return
        prefix = storage.public_url('x')[:-1]
        label = f'{self.model._meta.app_label}.{self.model.__name__}'
        done, skipped, errors = [], 0, []
        for obj in queryset[:40]:
            if not (obj.image or '').startswith(prefix):
                skipped += 1
                continue
            status, old_size, new_size, result = shrink(obj.image, label, apply=True)
            if status == 'ok':
                obj.image = result
                obj.save(update_fields=['image'])
                done.append(f'{old_size // 1024}KB → {new_size // 1024}KB')
            elif status == 'error':
                errors.append(f'{obj}: {result}')
            else:
                skipped += 1
        if done:
            self.message_user(request, f'⚡ Picha {len(done)} zimepunguzwa: ' + ', '.join(done[:8]))
        if skipped:
            self.message_user(request, f'Picha {skipped} zimerukwa (tayari ndogo / si za Supabase / hakuna picha).')
        for e in errors[:5]:
            self.message_user(request, e, level=messages.ERROR)


class PreviewMixin:
    @admin.display(description='Preview')
    def preview(self, obj):
        if not obj.image:
            return format_html('<span style="color:#999">— no image —</span>')
        return format_html(
            '<img src="{}" style="height:52px;width:92px;object-fit:cover;'
            'border-radius:6px;border:1px solid #ddd">',
            obj.cdn(184, 104),
        )


@admin.register(HeroSlide)
class HeroSlideAdmin(PreviewMixin, admin.ModelAdmin):
    form = HeroSlideForm
    list_display = ('preview', 'headline', 'eyebrow', 'order', 'is_active')
    list_editable = ('order', 'is_active')
    list_display_links = ('headline',)
    fieldsets = (
        ('Photo', {
            'fields': ('image', 'focal'),
            'description': 'Click the upload button, choose a landscape photo '
                           '(at least 1920&times;1080), then Save.',
        }),
        ('Text', {
            'fields': ('eyebrow', 'headline', 'subheadline'),
            'description': 'Wrap words in *asterisks* to colour them gold, '
                           'e.g. <code>That *Drive Success*</code>',
        }),
        ('Buttons', {
            'fields': ('cta_label', 'cta_url', 'cta2_label', 'cta2_url'),
            'description': 'Usiandike namba za simu hapa. Tumia njia fupi — zinafuata namba '
                           'zilizowekwa kwenye Render:<br>'
                           '<code>whatsapp:bot</code> → JamiiBot ya demo &nbsp;·&nbsp; '
                           '<code>whatsapp:team</code> → WhatsApp ya timu &nbsp;·&nbsp; '
                           '<code>tel:team</code> → kupiga simu timu',
        }),
        ('Display', {'fields': ('is_active', 'order')}),
    )


@admin.register(PortfolioItem)
class PortfolioItemAdmin(OptimizeImagesMixin, PreviewMixin, admin.ModelAdmin):
    form = PortfolioItemForm
    list_display = ('preview', 'title', 'client', 'category', 'year', 'order', 'is_featured')
    list_editable = ('order', 'is_featured')
    list_display_links = ('title',)
    list_filter = ('category', 'is_featured')
    search_fields = ('title', 'client', 'summary')
    fieldsets = (
        ('Photo', {
            'fields': ('image',),
            'description': 'A screenshot of the live site works best — '
                           'at least 1600&times;1200, landscape.',
        }),
        ('Details', {'fields': ('title', 'client', 'category', 'summary', 'live_url', 'year')}),
        ('Display', {'fields': ('is_featured', 'order')}),
    )


@admin.register(Testimonial)
class TestimonialAdmin(OptimizeImagesMixin, PreviewMixin, admin.ModelAdmin):
    form = TestimonialForm
    list_display = ('preview', 'name', 'role', 'rating', 'order', 'is_active')
    list_editable = ('order', 'is_active')
    list_display_links = ('name',)
    fieldsets = (
        ('Photo', {
            'fields': ('image',),
            'description': 'Square headshot, at least 320&times;320. '
                           'Leave empty to show the person&rsquo;s initials instead.',
        }),
        ('Quote', {'fields': ('quote', 'name', 'role', 'rating')}),
        ('Display', {'fields': ('is_active', 'order')}),
    )

# ──────────────────────────────────────────────────────────────
# Maoni ya wateja (/feedback/)
# ──────────────────────────────────────────────────────────────
@admin.register(ClientFeedback)
class ClientFeedbackAdmin(admin.ModelAdmin):
    list_display = ('name', 'business', 'rating', 'allow_publish', 'allow_link', 'website', 'created_at', 'testimonial')
    list_filter = ('rating', 'allow_publish', 'allow_link', 'lang')
    search_fields = ('name', 'business', 'website', 'quote', 'improve')
    readonly_fields = ('created_at', 'testimonial')
    actions = ['make_testimonial']

    @admin.action(description='Tengeneza testimonial (imefichwa) kutoka maoni yaliyoruhusiwa')
    def make_testimonial(self, request, queryset):
        """Testimonial inaanza ikiwa imefichwa; mmiliki anaikagua kisha anaiwasha (is_active)."""
        made = skipped = 0
        for fb in queryset:
            if not fb.allow_publish or fb.testimonial_id:
                skipped += 1
                continue
            fb.testimonial = Testimonial.objects.create(
                quote=fb.quote[:400], name=fb.name[:120], role=fb.business[:140],
                rating=fb.rating, is_active=False)
            fb.save(update_fields=['testimonial'])
            made += 1
        msg = f'Testimonial {made} zimetengenezwa (zimefichwa: ziwashe kwenye Testimonials).'
        if skipped:
            msg += f' {skipped} zimerukwa (mteja hakuruhusu, au tayari ipo).'
        self.message_user(request, msg)
