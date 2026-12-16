"""
Argon2id kwa nenosiri (Des 16 2026, mmiliki: "Weka Argon2").

KWA NINI: Render inatupa CPU 0.15 tu. PBKDF2 ya Django (mizunguko 870,000)
ilichukua ~0.26s kwenye core moja ya kawaida, hivyo huenda ~2s kwenye Render,
kila login. Argon2id ya vigezo vya OWASP (19 MiB, t=2, p=1) ni ~0.025s
kwenye core ile ile, na bado inazuia kuvunja nenosiri kwa GPU kwa sababu
inahitaji kumbukumbu.

Default ya Django (100 MiB, p=8) haifai hapa: RAM ya Render ni 512 MB na
CPU ni ndogo, hivyo threads 8 hazisaidii.

`algorithm` inabaki 'argon2', kwa hiyo hash zinasomeka na Argon2PasswordHasher
ya kawaida, na Django inasasisha hash ya mtu vigezo vikibadilika.
"""
from django.contrib.auth.hashers import Argon2PasswordHasher


class JamiiArgon2PasswordHasher(Argon2PasswordHasher):
    time_cost = 2
    memory_cost = 19456      # KiB = 19 MiB (OWASP Password Storage Cheat Sheet)
    parallelism = 1
