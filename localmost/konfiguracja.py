"""Ustawienia aplikacji, ustawienia modeli i ich sprawdzanie.

Dwa pliki w katalogu aplikacji:
- ustawienia.json: edytowany ręcznie (ścieżka do llama-server, katalog modeli, porty).
  Celowo nie da się go zmienić przez stronę, bo wskazuje program, który aplikacja uruchamia.
- ustawienia_modeli.json: zapisywany przez aplikację (ustawienia ładowania i odpowiedzi każdego
  modelu, instrukcja systemowa dla nowych rozmów).
"""

import json
import os
import re
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

PLIK_USTAWIEN = "ustawienia.json"
PLIK_USTAWIEN_MODELI = "ustawienia_modeli.json"

TYPY_KV_CACHE = ("f32", "f16", "bf16", "f8_e4m3", "q8_0", "q4_0", "q4_1", "iq4_nl", "q5_0", "q5_1")
TRYBY_WCZYTYWANIA = ("auto", "mmap", "none", "mlock", "mmap+mlock")

DOMYSLNE_LADOWANIE = {
    "warstwy_gpu": "auto",
    "kontekst": 4096,
    "watki": -1,
    "flash_attention": "auto",
    "kv_cache_k": "f16",
    "kv_cache_v": "f16",
    # Poniższe mają wartości domyślne llama-server i trafiają do argumentów tylko po zmianie,
    # więc starsze wydania llama-server bez tych opcji nadal działają.
    "paczka": 2048,
    "wczytywanie": "auto",
    "moe_na_procesorze": 0,
    "przesuwanie_kontekstu": False,
    "rope_baza": 0.0,
    "rope_skala": 0.0,
}

DOMYSLNA_ODPOWIEDZ = {
    "temperatura": 0.8,
    "maks_dlugosc": -1,
    "top_k": 40,
    "top_p": 0.95,
    "min_p": 0.05,
    "kara_powtorzen": 1.1,
    "zakres_kary": 64,
    "kara_obecnosci": 0.0,
    "xtc_prawdopodobienstwo": 0.0,
    "xtc_prog": 0.1,
    "teksty_stopu": [],
    "seed": -1,
    # "" = jak w szablonie rozmowy modelu, "wylaczone" = bez rozumowania, inaczej poziom rozumowania
    "rozumowanie": "",
}
ROZUMOWANIE_WYLACZONE = "wylaczone"
# Autorzy, którzy zapisują zalecenia w pliku modelu, zwykle zakładają karę wyłączoną (1.0);
# wtedy domyślne 1.1 aplikacji nie jest dokładane.
KARA_DLA_MODELU_Z_ZALECENIAMI = 1.0

# Format pliku ustawień modeli z wersji 0.3: zapisywany dalej obok nowego, żeby starsza wersja
# aplikacji odczytała plik.
POLA_LADOWANIA_0_3 = ("warstwy_gpu", "kontekst", "watki", "flash_attention", "kv_cache_k", "kv_cache_v")
ODPOWIEDZ_0_3 = {"temperatura": 0.8, "maks_dlugosc": -1, "top_k": 40, "top_p": 0.95, "min_p": 0.05,
                 "kara_powtorzen": 1.0, "seed": -1}
MAKS_TEKSTOW_STOPU = 16
MAKS_INSTRUKCJA = 1_000_000


class BladUstawien(ValueError):
    pass


def _liczba_calkowita(nazwa, wartosc, minimum, maksimum):
    if isinstance(wartosc, str) and wartosc.strip().lstrip("-").isdigit():
        wartosc = int(wartosc)
    if isinstance(wartosc, bool) or not isinstance(wartosc, int):
        raise BladUstawien(f"{nazwa}: oczekiwana liczba całkowita")
    if not minimum <= wartosc <= maksimum:
        raise BladUstawien(f"{nazwa}: wartość spoza zakresu {minimum}..{maksimum}")
    return wartosc


def _liczba(nazwa, wartosc, minimum, maksimum):
    if isinstance(wartosc, str):
        try:
            wartosc = float(wartosc.replace(",", "."))
        except ValueError:
            raise BladUstawien(f"{nazwa}: oczekiwana liczba") from None
    if isinstance(wartosc, bool) or not isinstance(wartosc, (int, float)):
        raise BladUstawien(f"{nazwa}: oczekiwana liczba")
    if not minimum <= wartosc <= maksimum:
        raise BladUstawien(f"{nazwa}: wartość spoza zakresu {minimum}..{maksimum}")
    return float(wartosc)


def _tak_nie(nazwa, wartosc):
    if not isinstance(wartosc, bool):
        raise BladUstawien(f"{nazwa}: oczekiwane true albo false")
    return wartosc


def _teksty(nazwa, wartosc):
    if not isinstance(wartosc, list) or len(wartosc) > MAKS_TEKSTOW_STOPU:
        raise BladUstawien(f"{nazwa}: oczekiwana lista najwyżej {MAKS_TEKSTOW_STOPU} tekstów")
    for t in wartosc:
        if not isinstance(t, str) or not t or len(t) > 500:
            raise BladUstawien(f"{nazwa}: każdy tekst od 1 do 500 znaków")
    return list(wartosc)


def _rozumowanie(nazwa, wartosc):
    if not isinstance(wartosc, str) or not (wartosc == "" or re.fullmatch(r"[a-z][a-z0-9_-]{0,19}", wartosc)):
        raise BladUstawien(f"{nazwa}: oczekiwana nazwa poziomu rozumowania")
    return wartosc


def _wybor(nazwa, wartosc, dozwolone):
    if wartosc not in dozwolone:
        raise BladUstawien(f"{nazwa}: dozwolone wartości: {', '.join(dozwolone)}")
    return wartosc


def _sprawdz_pola(dane, domyslne):
    if not isinstance(dane, dict):
        raise BladUstawien("oczekiwany obiekt z ustawieniami")
    nieznane = set(dane) - set(domyslne)
    if nieznane:
        raise BladUstawien(f"nieznane ustawienia: {', '.join(sorted(nieznane))}")
    return {**domyslne, **dane}


def sprawdz_ladowanie(dane):
    """Zwraca kompletne, poprawne ustawienia ładowania albo zgłasza BladUstawien."""
    u = _sprawdz_pola(dane, DOMYSLNE_LADOWANIE)
    warstwy = u["warstwy_gpu"]
    if warstwy not in ("auto", "all"):
        warstwy = _liczba_calkowita("warstwy_gpu", warstwy, 0, 10000)
    watki = _liczba_calkowita("watki", u["watki"], -1, 1024)
    if watki == 0:
        raise BladUstawien("watki: -1 (automatycznie) albo co najmniej 1")
    return {
        "warstwy_gpu": warstwy,
        "kontekst": _liczba_calkowita("kontekst", u["kontekst"], 0, 10_000_000),
        "watki": watki,
        "flash_attention": _wybor("flash_attention", u["flash_attention"], ("auto", "on", "off")),
        "kv_cache_k": _wybor("kv_cache_k", u["kv_cache_k"], TYPY_KV_CACHE),
        "kv_cache_v": _wybor("kv_cache_v", u["kv_cache_v"], TYPY_KV_CACHE),
        "paczka": _liczba_calkowita("paczka", u["paczka"], 1, 1_000_000),
        "wczytywanie": _wybor("wczytywanie", u["wczytywanie"], TRYBY_WCZYTYWANIA),
        "moe_na_procesorze": _liczba_calkowita("moe_na_procesorze", u["moe_na_procesorze"], 0, 10000),
        "przesuwanie_kontekstu": _tak_nie("przesuwanie_kontekstu", u["przesuwanie_kontekstu"]),
        "rope_baza": _liczba("rope_baza", u["rope_baza"], 0, 1e9),
        "rope_skala": _liczba("rope_skala", u["rope_skala"], 0, 1000),
    }


def sprawdz_odpowiedz(dane):
    """Zwraca kompletne, poprawne ustawienia odpowiedzi albo zgłasza BladUstawien."""
    u = _sprawdz_pola(dane, DOMYSLNA_ODPOWIEDZ)
    maks = _liczba_calkowita("maks_dlugosc", u["maks_dlugosc"], -1, 10_000_000)
    if maks == 0:
        raise BladUstawien("maks_dlugosc: -1 (bez limitu) albo co najmniej 1")
    return {
        "temperatura": _liczba("temperatura", u["temperatura"], 0, 5),
        "maks_dlugosc": maks,
        "top_k": _liczba_calkowita("top_k", u["top_k"], 0, 100000),
        "top_p": _liczba("top_p", u["top_p"], 0, 1),
        "min_p": _liczba("min_p", u["min_p"], 0, 1),
        "kara_powtorzen": _liczba("kara_powtorzen", u["kara_powtorzen"], 0, 5),
        "zakres_kary": _liczba_calkowita("zakres_kary", u["zakres_kary"], -1, 10_000_000),
        "kara_obecnosci": _liczba("kara_obecnosci", u["kara_obecnosci"], 0, 2),
        "xtc_prawdopodobienstwo": _liczba("xtc_prawdopodobienstwo", u["xtc_prawdopodobienstwo"], 0, 1),
        "xtc_prog": _liczba("xtc_prog", u["xtc_prog"], 0, 1),
        "teksty_stopu": _teksty("teksty_stopu", u["teksty_stopu"]),
        "seed": _liczba_calkowita("seed", u["seed"], -1, 2**32 - 1),
        "rozumowanie": _rozumowanie("rozumowanie", u["rozumowanie"]),
    }


def sprawdz_nadpisania(dane):
    """Sprawdza wybrane pola ustawień odpowiedzi (te zmienione przez użytkownika); zwraca tylko je."""
    if not isinstance(dane, dict):
        raise BladUstawien("oczekiwany obiekt z ustawieniami")
    pelne = sprawdz_odpowiedz({**DOMYSLNA_ODPOWIEDZ, **dane})
    return {pole: pelne[pole] for pole in dane}


def domyslna_odpowiedz(zalecenia):
    """Wartości domyślne aplikacji dla modelu, zanim dojdą zalecenia z pliku i zmiany użytkownika."""
    domyslne = dict(DOMYSLNA_ODPOWIEDZ)
    if zalecenia:
        domyslne["kara_powtorzen"] = KARA_DLA_MODELU_Z_ZALECENIAMI
    return domyslne


def odpowiedz_modelu(nadpisania, zalecenia):
    """Ustawienia odpowiedzi dla modelu i skąd pochodzi każde pole: zmiana użytkownika
    ("twoje"), zalecenie z pliku modelu ("model") albo wartość domyślna aplikacji ("aplikacja")."""
    wartosci = {**domyslna_odpowiedz(zalecenia), **zalecenia, **nadpisania}
    zrodla = {pole: "twoje" if pole in nadpisania else "model" if pole in zalecenia else "aplikacja"
              for pole in DOMYSLNA_ODPOWIEDZ}
    return wartosci, zrodla


def _liczba_tekstem(w):
    return f"{w:g}"


def argumenty_llama_server(sciezka_modelu, ladowanie, port):
    """Argumenty dla llama-server (bez nazwy programu). Serwer słucha tylko na 127.0.0.1."""
    dodatkowe = []
    if ladowanie["paczka"] != DOMYSLNE_LADOWANIE["paczka"]:
        dodatkowe += ["-b", str(ladowanie["paczka"])]
    if ladowanie["wczytywanie"] != "auto":
        dodatkowe += ["-lm", ladowanie["wczytywanie"]]
    if ladowanie["moe_na_procesorze"] > 0:
        dodatkowe += ["--n-cpu-moe", str(ladowanie["moe_na_procesorze"])]
    if ladowanie["przesuwanie_kontekstu"]:
        dodatkowe += ["--context-shift"]
    if ladowanie["rope_baza"] > 0:
        dodatkowe += ["--rope-freq-base", _liczba_tekstem(ladowanie["rope_baza"])]
    if ladowanie["rope_skala"] > 0:
        dodatkowe += ["--rope-freq-scale", _liczba_tekstem(ladowanie["rope_skala"])]
    return [
        "-m", str(sciezka_modelu),
        "--host", "127.0.0.1",
        "--port", str(port),
        "--no-webui",
        "-ngl", str(ladowanie["warstwy_gpu"]),
        "-c", str(ladowanie["kontekst"]),
        "-t", str(ladowanie["watki"]),
        "-fa", ladowanie["flash_attention"],
        "-ctk", ladowanie["kv_cache_k"],
        "-ctv", ladowanie["kv_cache_v"],
        *dodatkowe,
    ]


def parametry_zapytania(odpowiedz):
    """Parametry zapytania do /v1/chat/completions; -1 oznacza wartość serwera, więc je pomijamy."""
    p = {
        "temperature": odpowiedz["temperatura"],
        "top_k": odpowiedz["top_k"],
        "top_p": odpowiedz["top_p"],
        "min_p": odpowiedz["min_p"],
        "repeat_penalty": odpowiedz["kara_powtorzen"],
        "repeat_last_n": odpowiedz["zakres_kary"],
        "presence_penalty": odpowiedz["kara_obecnosci"],
        "xtc_probability": odpowiedz["xtc_prawdopodobienstwo"],
        "xtc_threshold": odpowiedz["xtc_prog"],
    }
    if odpowiedz["teksty_stopu"]:
        p["stop"] = list(odpowiedz["teksty_stopu"])
    if odpowiedz["maks_dlugosc"] != -1:
        p["max_tokens"] = odpowiedz["maks_dlugosc"]
    if odpowiedz["seed"] != -1:
        p["seed"] = odpowiedz["seed"]
    # przekazywane do szablonu rozmowy modelu (enable_thinking, reasoning_effort)
    if odpowiedz["rozumowanie"] == ROZUMOWANIE_WYLACZONE:
        p["chat_template_kwargs"] = {"enable_thinking": False}
    elif odpowiedz["rozumowanie"]:
        p["chat_template_kwargs"] = {"reasoning_effort": odpowiedz["rozumowanie"]}
    return p


@dataclass(frozen=True)
class Ustawienia:
    katalog_aplikacji: Path
    llama_server: str
    katalog_modeli: Path
    katalog_rozmow: Path
    port: int
    port_modelu: int


def _domyslny_katalog_modeli():
    lmstudio = Path.home() / ".lmstudio" / "models"
    return str(lmstudio) if lmstudio.is_dir() else "modele"


def _sciezka(katalog_aplikacji, wartosc):
    p = Path(os.path.expandvars(os.path.expanduser(wartosc)))
    return p if p.is_absolute() else katalog_aplikacji / p


def wczytaj_ustawienia(katalog_aplikacji):
    """Czyta ustawienia.json; przy pierwszym uruchomieniu tworzy go z wartościami domyślnymi."""
    plik = katalog_aplikacji / PLIK_USTAWIEN
    if not plik.exists():
        domyslne = {
            "llama_server": shutil.which("llama-server") or "",
            "katalog_modeli": _domyslny_katalog_modeli(),
            "katalog_rozmow": "rozmowy",
            "port": 8765,
            "port_modelu": 8766,
        }
        plik.write_text(json.dumps(domyslne, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        dane = json.loads(plik.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise BladUstawien(f"{plik}: niepoprawny JSON ({e})") from None
    if not isinstance(dane, dict):
        raise BladUstawien(f"{plik}: oczekiwany obiekt JSON")
    port = _liczba_calkowita("port", dane.get("port", 8765), 1024, 65535)
    port_modelu = _liczba_calkowita("port_modelu", dane.get("port_modelu", 8766), 1024, 65535)
    if port == port_modelu:
        raise BladUstawien("port i port_modelu muszą być różne")
    llama = dane.get("llama_server", "")
    if not isinstance(llama, str):
        raise BladUstawien("llama_server: oczekiwana ścieżka (tekst)")
    katalogi = {}
    for nazwa, domyslny in (("katalog_modeli", "modele"), ("katalog_rozmow", "rozmowy")):
        wartosc = dane.get(nazwa, domyslny)
        if not isinstance(wartosc, str) or not wartosc:
            raise BladUstawien(f"{nazwa}: oczekiwana ścieżka (tekst)")
        katalogi[nazwa] = _sciezka(katalog_aplikacji, wartosc)
    return Ustawienia(
        katalog_aplikacji=katalog_aplikacji,
        llama_server=str(_sciezka(katalog_aplikacji, llama)) if llama else "",
        katalog_modeli=katalogi["katalog_modeli"],
        katalog_rozmow=katalogi["katalog_rozmow"],
        port=port,
        port_modelu=port_modelu,
    )


def zapisz_json_atomowo(plik, dane):
    tymczasowy = plik.with_name(plik.name + ".tmp")
    tymczasowy.write_text(json.dumps(dane, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tymczasowy, plik)


class UstawieniaModeli:
    """Ustawienia zapisywane przez aplikację. Uszkodzony plik jest odkładany obok, nie blokuje startu.

    W pliku: "profile" (dla każdego modelu ustawienia ładowania i zmienione przez użytkownika
    ustawienia odpowiedzi), "instrukcja_domyslna" oraz "modele" i "odpowiedz" w formacie wersji 0.3.
    """

    def __init__(self, plik):
        self._plik = plik
        self._blokada = threading.Lock()
        self._dane = {"profile": {}, "instrukcja_domyslna": ""}
        if plik.exists():
            try:
                self._dane = self._wczytaj(json.loads(plik.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, BladUstawien, AttributeError, TypeError):
                os.replace(plik, plik.with_name(plik.name + ".uszkodzony"))

    @staticmethod
    def _wczytaj(surowe):
        profile = {}
        if "profile" in surowe:
            for model, p in surowe["profile"].items():
                profile[str(model)] = {"ladowanie": sprawdz_ladowanie(p.get("ladowanie", {})),
                                       "odpowiedz": sprawdz_nadpisania(p.get("odpowiedz", {}))}
        else:
            # plik z wersji 0.3: wspólne ustawienia odpowiedzi; zmienione pola przechodzą do modeli
            wspolne = sprawdz_nadpisania(surowe.get("odpowiedz", {}))
            zmienione = {k: v for k, v in wspolne.items() if ODPOWIEDZ_0_3.get(k) != v}
            for model, ladowanie in surowe.get("modele", {}).items():
                profile[str(model)] = {"ladowanie": sprawdz_ladowanie(ladowanie),
                                       "odpowiedz": dict(zmienione)}
        instrukcja = surowe.get("instrukcja_domyslna", "")
        if not isinstance(instrukcja, str) or len(instrukcja) > MAKS_INSTRUKCJA:
            raise BladUstawien("instrukcja_domyslna: oczekiwany tekst")
        return {"profile": profile, "instrukcja_domyslna": instrukcja}

    def _zapisz(self):
        profile = self._dane["profile"]
        zgodne_0_3 = {m: {k: p["ladowanie"][k] for k in POLA_LADOWANIA_0_3} for m, p in profile.items()}
        zapisz_json_atomowo(self._plik, {**self._dane, "modele": zgodne_0_3,
                                         "odpowiedz": dict(ODPOWIEDZ_0_3)})

    def _profil(self, model):
        return self._dane["profile"].setdefault(
            model, {"ladowanie": dict(DOMYSLNE_LADOWANIE), "odpowiedz": {}})

    def ladowanie(self, model):
        with self._blokada:
            p = self._dane["profile"].get(model)
            return dict(p["ladowanie"] if p else DOMYSLNE_LADOWANIE)

    def nadpisania(self, model):
        with self._blokada:
            p = self._dane["profile"].get(model)
            return dict(p["odpowiedz"]) if p else {}

    def instrukcja_domyslna(self):
        with self._blokada:
            return self._dane["instrukcja_domyslna"]

    def ustaw_ladowanie(self, model, ladowanie):
        with self._blokada:
            self._profil(model)["ladowanie"] = dict(ladowanie)
            self._zapisz()

    def zmien_nadpisania(self, model, zmiany):
        """Zmienia tylko podane pola; None usuwa zmianę pola (wraca wartość zalecana)."""
        if not isinstance(zmiany, dict):
            raise BladUstawien("oczekiwany obiekt ze zmianami")
        nieznane = set(zmiany) - set(DOMYSLNA_ODPOWIEDZ)
        if nieznane:
            raise BladUstawien(f"nieznane ustawienia: {', '.join(sorted(nieznane))}")
        nowe = sprawdz_nadpisania({k: v for k, v in zmiany.items() if v is not None})
        with self._blokada:
            odpowiedz = self._profil(model)["odpowiedz"]
            for pole, w in zmiany.items():
                if w is None:
                    odpowiedz.pop(pole, None)
            odpowiedz.update(nowe)
            self._zapisz()

    def ustaw_instrukcje_domyslna(self, tekst):
        if not isinstance(tekst, str) or len(tekst) > MAKS_INSTRUKCJA:
            raise BladUstawien("instrukcja: oczekiwany tekst")
        with self._blokada:
            self._dane["instrukcja_domyslna"] = tekst
            self._zapisz()
