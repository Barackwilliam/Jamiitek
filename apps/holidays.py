"""
Kalenda ya sikukuu za Tanzania (za serikali na za dini) kwa salamu za email (apps/greetings.py).

Chanzo: orodha rasmi ya sikukuu za umma za Tanzania (Sheria ya Sikukuu za Umma, Cap. 35).
  • Tarehe zisizobadilika: Mwaka Mpya, Mapinduzi ya Zanzibar, Karume, Muungano, Wafanyakazi,
    Saba Saba, Nane Nane, Nyerere, Uhuru, Christmas, Boxing Day.
  • Zinazohama: Ijumaa Kuu, Pasaka, Jumatatu ya Pasaka (hesabu ya Gregorian), Eid al-Fitr,
    Eid al-Adha, Maulid (kalenda ya Hijri ya hesabu).

Sikukuu za Kiislamu zinategemea kuonekana kwa mwezi, kwa hiyo tarehe ya hesabu inaweza kutofautiana
siku 1 na ile itakayotangazwa. `KNOWN_DATES` ina tarehe zilizothibitishwa (zinashinda hesabu), na
Manage -> Salamu za sikukuu inaruhusu kubadilisha tarehe ya salamu kabla haijatumwa.

`send` = je salamu inatumwa kwa default. Siku zinazofuatana (Ijumaa Kuu/Pasaka/Jumatatu ya Pasaka,
Christmas/Boxing Day) zinapata email MOJA, ili watu wasipate barua tatu ndani ya siku nne
(wangejiondoa). Zinaonekana kwenye kalenda na zinaweza kuwashwa Manage.
"""
from dataclasses import dataclass
from datetime import date, timedelta
import math


@dataclass(frozen=True)
class Occasion:
    key: str            # 'christmas'
    name: str           # 'Christmas Day'
    when: date
    kind: str           # 'national' | 'christian' | 'muslim'
    send: bool = True
    moves: bool = False  # tarehe inategemea mwezi (inaweza kusogea siku 1)

    @property
    def code(self):
        """Ufunguo wa kudumu wa salamu moja: 'christmas-2026'."""
        return f'{self.key}-{self.when.year}'


# key, jina, mwezi, siku, aina, send
FIXED = (
    ('new-year', "New Year's Day", 1, 1, 'national', True),
    ('zanzibar-revolution', 'Zanzibar Revolution Day', 1, 12, 'national', True),
    ('karume-day', 'Karume Day', 4, 7, 'national', True),
    ('union-day', 'Union Day', 4, 26, 'national', True),
    ('workers-day', "Workers' Day", 5, 1, 'national', True),
    ('saba-saba', 'Saba Saba Day', 7, 7, 'national', True),
    ('nane-nane', 'Nane Nane (Farmers\' Day)', 8, 8, 'national', True),
    ('nyerere-day', 'Mwalimu Nyerere Day', 10, 14, 'national', True),
    ('independence-day', 'Independence Day', 12, 9, 'national', True),
    ('christmas', 'Christmas Day', 12, 25, 'christian', True),
    ('boxing-day', 'Boxing Day', 12, 26, 'christian', False),
)

# Tarehe zilizothibitishwa za sikukuu zinazohama: (key, mwaka) -> date.
# Ongeza hapa tarehe rasmi ikitangazwa, au badilisha tarehe ya salamu kwenye Manage.
KNOWN_DATES = {}

_HIJRI_EPOCH = date(622, 7, 19).toordinal()   # 1 Muharram 1 AH (kalenda ya hesabu, Gregorian)


def hijri_to_gregorian(year, month, day):
    """Kalenda ya Hijri ya hesabu (civil/tabular). Kosa la kawaida: siku 0-1 dhidi ya kuonekana kwa mwezi."""
    ordinal = (day + math.ceil(29.5 * (month - 1)) + (year - 1) * 354
               + (3 + 11 * year) // 30 + _HIJRI_EPOCH - 1)
    return date.fromordinal(ordinal)


def _hijri_in(greg_year, month, day):
    """Tarehe zote za Gregorian ndani ya `greg_year` zinazolingana na mwezi/siku ya Hijri."""
    approx = int((greg_year - 622) * 33 / 32)
    out = []
    for hy in range(approx - 1, approx + 3):
        d = hijri_to_gregorian(hy, month, day)
        if d.year == greg_year:
            out.append(d)
    return out


def easter_sunday(year):
    """Pasaka (Gregorian) — algorithm ya 'Anonymous Gregorian'."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def occasions_for_year(year):
    """Sikukuu zote za Tanzania za mwaka mmoja, kwa mpangilio wa tarehe."""
    out = [Occasion(k, n, date(year, m, d), kind, send) for k, n, m, d, kind, send in FIXED]

    easter = easter_sunday(year)
    out += [
        Occasion('good-friday', 'Good Friday', easter - timedelta(days=2), 'christian', False),
        Occasion('easter', 'Easter', easter, 'christian', True),
        Occasion('easter-monday', 'Easter Monday', easter + timedelta(days=1), 'christian', False),
    ]

    for key, name, hm, hd in (('eid-al-fitr', 'Eid al-Fitr', 10, 1),
                              ('eid-al-adha', 'Eid al-Adha', 12, 10),
                              ('maulid', 'Maulid (the Prophet\'s Birthday)', 3, 12)):
        for d in _hijri_in(year, hm, hd):
            known = KNOWN_DATES.get((key, year))
            out.append(Occasion(key, name, known or d, 'muslim', True, moves=not known))
    return sorted(out, key=lambda o: (o.when, o.key))


def upcoming(today, days=60):
    """Sikukuu kuanzia `today` hadi siku `days` mbele."""
    end = today + timedelta(days=days)
    items = []
    for y in range(today.year, end.year + 1):
        items += [o for o in occasions_for_year(y) if today <= o.when <= end]
    return items


def find(code):
    """Occasion kwa ufunguo wake ('christmas-2026'), au None."""
    try:
        key, year = code.rsplit('-', 1)
        year = int(year)
    except (ValueError, AttributeError):
        return None
    return next((o for o in occasions_for_year(year) if o.key == key), None)
