"""
Credentials vault: logins za mifumo tunayowatengenezea wateja.

Kila mradi (website/app/mfumo) una sehemu kadhaa (backend hosting, database,
domain, email…). Username inakaa wazi ili itafutike; password na "ziada"
zinasimbwa kwa Fernet (`FERNET_KEY`), hivyo database ikivuja peke yake
hazisomeki. Kila kuona/kunakili/kubadilisha kunaandikwa kwenye VaultLog.
"""
from django.conf import settings
from django.db import models

from .crypto import EncryptedJSONField


class VaultProject(models.Model):
    KINDS = [('website', 'Website'), ('app', 'App'), ('system', 'Mfumo')]

    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, choices=KINDS, default='website')
    url = models.CharField('Link', max_length=300, blank=True)
    client = models.ForeignKey('apps.Client', null=True, blank=True,
                               on_delete=models.SET_NULL, related_name='vault_projects')
    client_name = models.CharField('Mteja (kama hayupo kwenye Clients)', max_length=120, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Vault project'

    def __str__(self):
        return self.name

    @property
    def owner(self):
        return self.client.name if self.client_id else self.client_name


class VaultEntry(models.Model):
    CATEGORIES = [
        ('hosting', 'Backend hosting'),
        ('database', 'Database'),
        ('domain', 'Domain'),
        ('email', 'Email'),
        ('admin', 'Admin ya website'),
        ('other', 'Nyingine'),
    ]

    project = models.ForeignKey(VaultProject, on_delete=models.CASCADE, related_name='entries')
    category = models.CharField(max_length=12, choices=CATEGORIES, default='hosting')
    platform = models.CharField(max_length=80)
    login_url = models.CharField(max_length=300, blank=True)
    username = models.CharField('Email / Username', max_length=200, blank=True)
    # {'password': '...', 'extra': '...'} — imesimbwa
    secret = EncryptedJSONField()
    order = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Vault entry'

    def __str__(self):
        return f'{self.project} · {self.platform}'

    @property
    def has_password(self):
        return bool((self.secret or {}).get('password'))

    @property
    def has_extra(self):
        return bool((self.secret or {}).get('extra'))


class VaultLog(models.Model):
    ACTIONS = [
        ('unlock', 'alifungua vault'),
        ('view', 'aliona'),
        ('copy', 'alinakili'),
        ('create', 'aliongeza'),
        ('update', 'alibadilisha'),
        ('delete', 'alifuta'),
        ('fail', 'alikosea code'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    project = models.ForeignKey(VaultProject, null=True, blank=True, on_delete=models.SET_NULL, related_name='logs')
    label = models.CharField(max_length=200, blank=True)
    action = models.CharField(max_length=10, choices=ACTIONS)
    ip = models.GenericIPAddressField(null=True, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-at']
        verbose_name = 'Vault log'
