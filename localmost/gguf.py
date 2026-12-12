"""Reading from the GGUF file header: response settings recommended by the model's author and the
reasoning options supported by the model's chat template.

The model's author can store general.sampling.* keys in the file (the same ones llama.cpp reads).
The chat template (tokenizer.chat_template) shows whether the model accepts enable_thinking
and reasoning_effort. Only the metadata header is read; a damaged or unusual file
gives an empty result.
"""

import functools
import re
import struct

from .konfiguracja import ROZUMOWANIE_WYLACZONE, BladUstawien, sprawdz_nadpisania

KLUCZE = {
    "general.sampling.temp": "temperatura",
    "general.sampling.top_k": "top_k",
    "general.sampling.top_p": "top_p",
    "general.sampling.min_p": "min_p",
    "general.sampling.penalty_repeat": "kara_powtorzen",
    "general.sampling.penalty_last_n": "zakres_kary",
    "general.sampling.xtc_probability": "xtc_prawdopodobienstwo",
    "general.sampling.xtc_threshold": "xtc_prog",
}
CALKOWITE = {"top_k", "zakres_kary"}
KLUCZ_SZABLONU = "tokenizer.chat_template"

BRAK_ROZUMOWANIA = {"poziomy": [], "domyslny": None, "wylaczanie": False}
_KOLEJNOSC_POZIOMOW = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
_POZIOMY_GDY_NIEZNANE = ("low", "medium", "high")
_NAZWA = r"['\"]([a-z][a-z0-9_-]{0,19})['\"]"

# GGUF type -> struct format (little-endian)
_PROSTE = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f", 7: "<?",
           10: "<Q", 11: "<q", 12: "<d"}
_TEKST, _TABLICA = 8, 9
_MAKS_WPISOW = 100_000
_MAKS_TEKST = 64 * 1024 * 1024


class _Blad(Exception):
    pass


class _Czytnik:
    def __init__(self, f):
        self._f = f

    def bajty(self, n):
        dane = self._f.read(n)
        if len(dane) != n:
            raise _Blad("koniec pliku")
        return dane

    def pomin(self, n):
        self._f.seek(n, 1)

    def liczba(self, fmt):
        return struct.unpack(fmt, self.bajty(struct.calcsize(fmt)))[0]

    def dlugosc_tekstu(self):
        n = self.liczba("<Q")
        if n > _MAKS_TEKST:
            raise _Blad("za długi tekst")
        return n

    def tekst(self):
        return self.bajty(self.dlugosc_tekstu()).decode("utf-8", errors="replace")

    def wartosc(self, typ, potrzebna):
        if typ in _PROSTE:
            return self.liczba(_PROSTE[typ])
        if typ == _TEKST:
            if potrzebna:
                return self.tekst()
            self.pomin(self.dlugosc_tekstu())
            return None
        if typ == _TABLICA:
            typ_elementu, ile = self.liczba("<I"), self.liczba("<Q")
            if typ_elementu in _PROSTE:
                self.pomin(struct.calcsize(_PROSTE[typ_elementu]) * ile)
            elif typ_elementu == _TEKST:
                for _ in range(ile):
                    self.pomin(self.dlugosc_tekstu())
            elif typ_elementu == _TABLICA:
                for _ in range(ile):
                    self.wartosc(_TABLICA, False)
            else:
                raise _Blad("nieznany typ")
            return None
        raise _Blad("nieznany typ")


def _metadane(sciezka):
    surowe = {}
    with open(sciezka, "rb") as f:
        c = _Czytnik(f)
        if c.bajty(4) != b"GGUF":
            raise _Blad("to nie jest plik GGUF")
        if c.liczba("<I") not in (2, 3):
            raise _Blad("nieobsługiwana wersja GGUF")
        c.liczba("<Q")  # number of tensors
        wpisy = c.liczba("<Q")
        if wpisy > _MAKS_WPISOW:
            raise _Blad("za dużo metadanych")
        for _ in range(wpisy):
            klucz = c.tekst()
            potrzebny = klucz in KLUCZE or klucz == KLUCZ_SZABLONU
            w = c.wartosc(c.liczba("<I"), potrzebny)
            if potrzebny:
                surowe[KLUCZE.get(klucz, klucz)] = w
    return surowe


def _na_liczbe(pole, w):
    if isinstance(w, str):
        w = float(w.strip().replace(",", "."))
    if isinstance(w, bool) or not isinstance(w, (int, float)):
        raise ValueError(pole)
    if pole in CALKOWITE:
        if w != int(w):
            raise ValueError(pole)
        return int(w)
    return float(f"{w:.6g}")  # float32 from the file: 0.6 instead of 0.6000000238


def opcje_rozumowania(szablon):
    """What the chat template allows to set: reasoning levels (reasoning_effort), the template's
    default level and whether reasoning can be turned off (enable_thinking)."""
    if not isinstance(szablon, str) or not szablon:
        return dict(BRAK_ROZUMOWANIA)
    poziomy, domyslny = set(), None
    if "reasoning_effort" in szablon:
        for m in re.finditer(r"reasoning_effort\s*[!=]=\s*" + _NAZWA, szablon):
            poziomy.add(m.group(1))
        for m in re.finditer(r"reasoning_effort\s+(?:not\s+)?in\s*[\(\[]([^\)\]]*)[\)\]]", szablon):
            poziomy.update(re.findall(_NAZWA, m.group(1)))
        m = re.search(r"reasoning_effort\s*\|\s*default\(\s*" + _NAZWA, szablon) or \
            re.search(r"set\s+reasoning_effort\s*=\s*" + _NAZWA, szablon)
        if m:
            domyslny = m.group(1)
        if not poziomy:
            # the template inserts the level into the text without a list of allowed values
            poziomy.update(_POZIOMY_GDY_NIEZNANE)
        if domyslny:
            poziomy.add(domyslny)
    znane = [p for p in _KOLEJNOSC_POZIOMOW if p in poziomy]
    return {"poziomy": znane + sorted(poziomy - set(znane)), "domyslny": domyslny,
            "wylaczanie": "enable_thinking" in szablon}


@functools.lru_cache(maxsize=64)
def _odczyt(sciezka, _mtime, _rozmiar):
    try:
        surowe = _metadane(sciezka)
    except (OSError, _Blad, struct.error):
        return {}, dict(BRAK_ROZUMOWANIA)
    szablon = surowe.pop(KLUCZ_SZABLONU, None)
    wynik = {}
    for pole, w in surowe.items():
        try:
            wynik.update(sprawdz_nadpisania({pole: _na_liczbe(pole, w)}))
        except (ValueError, OverflowError, BladUstawien):
            continue
    return wynik, opcje_rozumowania(szablon)


def _z_pliku(sciezka):
    try:
        s = sciezka.stat()
    except OSError:
        return {}, dict(BRAK_ROZUMOWANIA)
    return _odczyt(str(sciezka), s.st_mtime_ns, s.st_size)


def zalecenia(sciezka):
    """Response settings recommended in the model file, under the application's field names; {} when none."""
    return dict(_z_pliku(sciezka)[0])


def rozumowanie(sciezka):
    """Reasoning options from the chat template in the model file (see opcje_rozumowania)."""
    opcje = _z_pliku(sciezka)[1]
    return {**opcje, "poziomy": list(opcje["poziomy"])}


def dozwolone_rozumowanie(wartosc, opcje):
    """Whether the reasoning setting matches the model's chat template."""
    if wartosc == "":
        return True
    if wartosc == ROZUMOWANIE_WYLACZONE:
        return opcje["wylaczanie"]
    return wartosc in opcje["poziomy"]


cache_clear = _odczyt.cache_clear
zalecenia.cache_clear = _odczyt.cache_clear
