"""Ustawienia aplikacji, ustawienia modeli i ich sprawdzanie.

Dwa pliki w katalogu aplikacji:
- ustawienia.json: edytowany ręcznie (ścieżka do llama-server, katalog modeli, porty).
  Celowo nie da się go zmienić przez stronę, bo wskazuje program, który aplikacja uruchamia.
- ustawienia_modeli.json: zapisywany przez aplikację (ustawienia ładowania każdego modelu
  i ustawienia odpowiedzi).
"""

import json
import os
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path

PLIK_USTAWIEN = "ustawienia.json"
PLIK_USTAWIEN_MODELI = "ustawienia_modeli.json"

TYPY_KV_CACHE = ("f32", "f16", "bf16", "f8_e4m3", "q8_0", "q4_0", "q4_1", "iq4_nl", "q5_0", "q5_1")

DOMYSLNE_LADOWANIE = {
    "warstwy_gpu": "auto",
    "kontekst": 4096,
    "watki": -1,
    "flash_attention": "auto",
    "kv_cache_k": "f16",
    "kv_cache_v": "f16",
}

DOMYSLNA_ODPOWIEDZ = {
    "temperatura": 0.8,
    "maks_dlugosc": -1,
    "top_k": 40,
    "top_p": 0.95,
    "min_p": 0.05,
    "kara_powtorzen": 1.0,
    "seed": -1,
}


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
        "seed": _liczba_calkowita("seed", u["seed"], -1, 2**32 - 1),
    }


def argumenty_llama_server(sciezka_modelu, ladowanie, port):
    """Argumenty dla llama-server (bez nazwy programu). Serwer słucha tylko na 127.0.0.1."""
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
    ]


def parametry_zapytania(odpowiedz):
    """Parametry zapytania do /v1/chat/completions; -1 oznacza wartość serwera, więc je pomijamy."""
    p = {
        "temperature": odpowiedz["temperatura"],
        "top_k": odpowiedz["top_k"],
        "top_p": odpowiedz["top_p"],
        "min_p": odpowiedz["min_p"],
        "repeat_penalty": odpowiedz["kara_powtorzen"],
    }
    if odpowiedz["maks_dlugosc"] != -1:
        p["max_tokens"] = odpowiedz["maks_dlugosc"]
    if odpowiedz["seed"] != -1:
        p["seed"] = odpowiedz["seed"]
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
    """Ustawienia zapisywane przez aplikację. Uszkodzony plik jest odkładany obok, nie blokuje startu."""

    def __init__(self, plik):
        self._plik = plik
        self._blokada = threading.Lock()
        self._dane = {"modele": {}, "odpowiedz": dict(DOMYSLNA_ODPOWIEDZ)}
        if plik.exists():
            try:
                self._dane = self._wczytaj(json.loads(plik.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, BladUstawien, AttributeError, TypeError):
                os.replace(plik, plik.with_name(plik.name + ".uszkodzony"))

    @staticmethod
    def _wczytaj(surowe):
        modele = {}
        for model, ladowanie in surowe.get("modele", {}).items():
            modele[str(model)] = sprawdz_ladowanie(ladowanie)
        return {"modele": modele, "odpowiedz": sprawdz_odpowiedz(surowe.get("odpowiedz", {}))}

    def ladowanie(self, model):
        with self._blokada:
            return dict(self._dane["modele"].get(model, DOMYSLNE_LADOWANIE))

    def wszystkie_ladowania(self):
        with self._blokada:
            return {m: dict(u) for m, u in self._dane["modele"].items()}

    def odpowiedz(self):
        with self._blokada:
            return dict(self._dane["odpowiedz"])

    def ustaw_ladowanie(self, model, ladowanie):
        with self._blokada:
            self._dane["modele"][model] = dict(ladowanie)
            zapisz_json_atomowo(self._plik, self._dane)

    def ustaw_odpowiedz(self, odpowiedz):
        with self._blokada:
            self._dane["odpowiedz"] = dict(odpowiedz)
            zapisz_json_atomowo(self._plik, self._dane)
