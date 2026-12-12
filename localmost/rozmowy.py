"""Conversations saved as JSON files, one file per conversation."""

import json
import re
import secrets
import threading
from datetime import datetime

from .konfiguracja import zapisz_json_atomowo

WZOR_ID = r"^\d{8}-\d{6}-[0-9a-z]{4}$"
_ID = re.compile(WZOR_ID)
_ROLE = ("user", "assistant")
_POLA_ROZMOWY = {"tytul", "instrukcja_systemowa", "wiadomosci"}
_POLA_WIADOMOSCI = {"rola", "tresc", "rozumowanie", "statystyki"}
# model response statistics: numbers (tokens, times) and the reason the response ended
_POLA_STATYSTYK = {"tokeny", "tokeny_na_s", "tokeny_zapytania", "pierwszy_token_s", "czas_s", "kontekst"}
_POWODY_KONCA = {"model", "model_lub_tekst", "dlugosc", "kontekst", "zatrzymane", "blad", "przerwane"}


class BladRozmowy(ValueError):
    pass


def _teraz():
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def _sprawdz_statystyki(s):
    if not isinstance(s, dict) or set(s) - _POLA_STATYSTYK - {"koniec"}:
        raise BladRozmowy("statystyki: nieznane pola")
    for pole in _POLA_STATYSTYK & set(s):
        w = s[pole]
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0 <= w < 1e12:
            raise BladRozmowy(f"statystyki: {pole} musi być liczbą")
    if "koniec" in s and not (isinstance(s["koniec"], str) and s["koniec"] in _POWODY_KONCA):
        raise BladRozmowy("statystyki: nieznany powód zakończenia")


def _sprawdz(dane):
    if not isinstance(dane, dict):
        raise BladRozmowy("oczekiwany obiekt rozmowy")
    nieznane = set(dane) - _POLA_ROZMOWY
    if nieznane:
        raise BladRozmowy(f"nieznane pola: {', '.join(sorted(nieznane))}")
    for pole in ("tytul", "instrukcja_systemowa"):
        if not isinstance(dane.get(pole, ""), str):
            raise BladRozmowy(f"{pole}: oczekiwany tekst")
    wiadomosci = dane.get("wiadomosci", [])
    if not isinstance(wiadomosci, list):
        raise BladRozmowy("wiadomosci: oczekiwana lista")
    for w in wiadomosci:
        if not isinstance(w, dict) or set(w) - _POLA_WIADOMOSCI:
            raise BladRozmowy("wiadomość: dozwolone pola rola, tresc, rozumowanie, statystyki")
        if w.get("rola") not in _ROLE:
            raise BladRozmowy("wiadomość: rola user albo assistant")
        if not isinstance(w.get("tresc"), str) or not isinstance(w.get("rozumowanie", ""), str):
            raise BladRozmowy("wiadomość: treść musi być tekstem")
        if "statystyki" in w:
            _sprawdz_statystyki(w["statystyki"])


class Rozmowy:
    def __init__(self, katalog):
        self._katalog = katalog
        self._blokada = threading.Lock()

    def _plik(self, identyfikator):
        if not isinstance(identyfikator, str) or not _ID.match(identyfikator):
            return None
        return self._katalog / f"{identyfikator}.json"

    def utworz(self):
        self._katalog.mkdir(parents=True, exist_ok=True)
        with self._blokada:
            while True:
                identyfikator = datetime.now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
                plik = self._plik(identyfikator)
                if not plik.exists():
                    break
            teraz = _teraz()
            rozmowa = {"id": identyfikator, "tytul": "", "instrukcja_systemowa": "",
                       "utworzono": teraz, "zmieniono": teraz, "wiadomosci": []}
            zapisz_json_atomowo(plik, rozmowa)
            return rozmowa

    def wczytaj(self, identyfikator):
        plik = self._plik(identyfikator)
        if plik is None or not plik.exists():
            return None
        try:
            return json.loads(plik.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    def zapisz(self, identyfikator, dane):
        plik = self._plik(identyfikator)
        if plik is None:
            raise BladRozmowy("niepoprawny identyfikator rozmowy")
        _sprawdz(dane)
        with self._blokada:
            stara = self.wczytaj(identyfikator)
            if stara is None:
                raise BladRozmowy("nie ma takiej rozmowy")
            rozmowa = {
                "id": identyfikator,
                "tytul": dane.get("tytul", stara.get("tytul", "")),
                "instrukcja_systemowa": dane.get("instrukcja_systemowa",
                                                 stara.get("instrukcja_systemowa", "")),
                "utworzono": stara.get("utworzono", _teraz()),
                "zmieniono": _teraz(),
                "wiadomosci": dane.get("wiadomosci", stara.get("wiadomosci", [])),
            }
            zapisz_json_atomowo(plik, rozmowa)
            return rozmowa

    def usun(self, identyfikator):
        plik = self._plik(identyfikator)
        if plik is None or not plik.exists():
            return False
        with self._blokada:
            plik.unlink()
        return True

    def lista(self):
        """Titles and dates, most recently changed first; damaged files are skipped."""
        if not self._katalog.is_dir():
            return []
        wynik = []
        for plik in self._katalog.glob("*.json"):
            rozmowa = self.wczytaj(plik.stem)
            if isinstance(rozmowa, dict) and "id" in rozmowa:
                wynik.append({"id": rozmowa["id"], "tytul": rozmowa.get("tytul", ""),
                              "zmieniono": rozmowa.get("zmieniono", "")})
        wynik.sort(key=lambda r: (r["zmieniono"], r["id"]), reverse=True)
        return wynik
