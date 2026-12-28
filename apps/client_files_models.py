"""
Manage → Picha na faili za wateja.

Picha za utalii, logo, design na kazi nyingine ambazo wateja wanamtumia
mmiliki. File lenyewe liko kwenye bucket ya SIRI ya Supabase
(`storage.private_bucket()`), si `media` ya umma; database inahifadhi
maelezo tu. Linafunguliwa na staff aliyeingia Manage kupitia
`client_files_views.client_file_raw`.
"""
from django.conf import settings
from django.db import models


class VisibleFileManager(models.Manager):
    """Manager ya kawaida: faili za sehemu ya siri (`hidden=True`) HAZIMO kamwe.

    Ndiyo `ClientFile.objects`, kwa hiyo orodha, utafutaji, hesabu, albamu
    (`album.files`), ZIP, kuhariri/kufuta na `client_file_raw` haziwezi kuziona
    hata kwa makosa. Sehemu ya siri pekee inatumia `ClientFile.vault`.
    """
    def get_queryset(self):
        return super().get_queryset().filter(hidden=False)


class VaultFileManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(hidden=True)


class ClientAlbum(models.Model):
    """Kundi la faili: picha zote za mteja mmoja au kazi moja (mf. websites 3 za mtu mmoja)."""
    name = models.CharField(max_length=120)
    client_name = models.CharField('Mteja', max_length=120, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ['-updated_at', '-id']
        verbose_name = 'Client album'

    def __str__(self):
        return self.name


class ClientFile(models.Model):
    KINDS = [
        ('utalii', 'Picha za utalii'),
        ('logo', 'Logo'),
        ('kazi', 'Kazi / design'),
        ('picha', 'Picha nyingine'),
        ('hati', 'Hati / nyaraka'),
        ('nyingine', 'Nyingine'),
    ]

    title = models.CharField(max_length=160)
    kind = models.CharField(max_length=12, choices=KINDS, default='picha', db_index=True)
    client_name = models.CharField('Mteja', max_length=120, blank=True, db_index=True)
    tags = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    album = models.ForeignKey(ClientAlbum, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name='files')

    path = models.CharField(max_length=255)
    thumb_path = models.CharField(max_length=255, blank=True)
    original_name = models.CharField(max_length=200)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField(default=0)
    original_size = models.PositiveBigIntegerField(default=0)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)

    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    # Sehemu ya siri (Des 28 2026): inaonekana tu kwa aliyefungua kwa namba yake
    hidden = models.BooleanField(default=False, db_index=True)
    # SHA-256 ya bytes zilizohifadhiwa: nakala zinazofanana kabisa zinazuiwa/kufutwa kwenye sehemu ya siri
    sha256 = models.CharField(max_length=64, blank=True, db_index=True)

    objects = VisibleFileManager()      # ya kwanza = default manager (bila za siri)
    vault = VaultFileManager()

    class Meta:
        ordering = ['-created_at', '-id']
        verbose_name = 'Client file'

    def __str__(self):
        return self.title

    @property
    def is_video(self):
        return (self.content_type or '').startswith('video/')

    @property
    def is_image(self):
        return bool(self.thumb_path)

    @property
    def ext(self):
        name = self.path or self.original_name
        return name.rsplit('.', 1)[-1].lower() if '.' in name else ''

    @property
    def download_name(self):
        stem = self.original_name.rsplit('.', 1)[0] if '.' in self.original_name else self.original_name
        return f'{stem or "file"}.{self.ext}' if self.ext else (stem or 'file')

    @property
    def tag_list(self):
        return [t.strip() for t in self.tags.split(',') if t.strip()]


class FileVaultPin(models.Model):
    """Namba ya kufungua sehemu ya siri ya Picha & Faili (superuser mmoja mmoja).

    Namba yenyewe haihifadhiwi popote: ni hash ya Django (Argon2id) tu. Makosa
    yanahesabiwa hapa (si cache) ili kufungiwa kudumu hata seva ikianza upya.
    """
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='file_vault_pin')
    pin_hash = models.CharField(max_length=255)
    failed = models.PositiveSmallIntegerField(default=0)
    lockouts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'File vault pin'

    def __str__(self):
        return f'pin #{self.user_id}'
