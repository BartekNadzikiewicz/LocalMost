"""Application settings, model settings and their validation.

Two files in the application directory:
- ustawienia.json: edited by hand (path to llama-server, models directory, ports).
  The page can change only the models directory; the path to llama-server is deliberately not
  changeable through the page, because it points to the program the application runs.
- ustawienia_modeli.json: written by the application (load and response settings of each
  model, the system instruction for new conversations).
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
    # The following have llama-server's default values and are added to the arguments only when changed,
    # so older llama-server releases without these options still work.
    "paczka": 2048,
    "wczytywanie": "auto",
    "moe_na_procesorze": 0,
    "przesuwanie_kontekstu": False,
    "rope_baza": 0.0,
    "rope_skala": 0.0,
    # token budget for thinking; -1 = no limit
    "limit_rozumowania": -1,
    # False keeps the context memory (KV cache) in RAM, leaving the graphics card for the model's layers
    "kontekst_na_karcie": True,
}
# Load settings added in version 0.7: written to the file only when changed, so that the file
# stays readable for older versions of the application as long as these options are not used.
POLA_LADOWANIA_OD_0_7 = ("limit_rozumowania", "kontekst_na_karcie")

DOMYSLNA_ODPOWIEDZ = {
    "temperatura": 0.8,
    "maks_dlugosc": -1,
    "top_k": 40,
    "top_p": 0.95,
    "min_p": 0.05,
    "kara_powtorzen": 1.1,
    "zakres_kary": 64,
    "kara_obecnosci": 0.0,
    "kara_czestosci": 0.0,
    "dry_mnoznik": 0.0,
    "dry_podstawa": 1.75,
    "dry_dlugosc": 2,
    "dry_zakres": 64,
    "mirostat": 0,
    "mirostat_tau": 5.0,
    "mirostat_eta": 0.1,
    "typical_p": 1.0,
    "top_n_sigma": -1.0,
    "dynatemp_zakres": 0.0,
    "dynatemp_wykladnik": 1.0,
    # [] = llama-server's order
    "kolejnosc_samplerow": [],
    "xtc_prawdopodobienstwo": 0.0,
    "xtc_prog": 0.1,
    "teksty_stopu": [],
    "seed": -1,
    # "" = as in the model's chat template, "wylaczone" = no reasoning, otherwise the reasoning level
    "rozumowanie": "",
}
ROZUMOWANIE_WYLACZONE = "wylaczone"
SAMPLERY = ("penalties", "dry", "top_n_sigma", "top_k", "typ_p", "top_p", "min_p", "xtc", "temperature")
# Response settings sent to llama-server only when changed (name in the request, the server's default),
# so that an unchanged setting never overrides what a newer or older llama-server does on its own.
PARAMETRY_DODATKOWE = {
    "kara_czestosci": "frequency_penalty",
    "dry_mnoznik": "dry_multiplier",
    "dry_podstawa": "dry_base",
    "dry_dlugosc": "dry_allowed_length",
    "dry_zakres": "dry_penalty_last_n",
    "mirostat": "mirostat",
    "mirostat_tau": "mirostat_tau",
    "mirostat_eta": "mirostat_eta",
    "typical_p": "typical_p",
    "top_n_sigma": "top_n_sigma",
    "dynatemp_zakres": "dynatemp_range",
    "dynatemp_wykladnik": "dynatemp_exponent",
}
# Authors who store recommendations in the model file usually assume the penalty is off (1.0);
# in that case the application's default 1.1 is not added.
KARA_DLA_MODELU_Z_ZALECENIAMI = 1.0

# Model settings file format from version 0.3: still written next to the new one, so that an older
# version of the application can read the file.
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


def _samplery(nazwa, wartosc):
    if not isinstance(wartosc, list) or len(set(map(str, wartosc))) != len(wartosc):
        raise BladUstawien(f"{nazwa}: oczekiwana lista nazw bez powtórzeń")
    for s in wartosc:
        if s not in SAMPLERY:
            raise BladUstawien(f"{nazwa}: dozwolone nazwy: {', '.join(SAMPLERY)}")
    return list(wartosc)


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
    """Returns complete, valid load settings or raises BladUstawien."""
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
        "limit_rozumowania": _liczba_calkowita("limit_rozumowania", u["limit_rozumowania"], -1, 10_000_000),
        "kontekst_na_karcie": _tak_nie("kontekst_na_karcie", u["kontekst_na_karcie"]),
    }


def sprawdz_odpowiedz(dane):
    """Returns complete, valid response settings or raises BladUstawien."""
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
        "kara_czestosci": _liczba("kara_czestosci", u["kara_czestosci"], 0, 2),
        "dry_mnoznik": _liczba("dry_mnoznik", u["dry_mnoznik"], 0, 100),
        "dry_podstawa": _liczba("dry_podstawa", u["dry_podstawa"], 1, 100),
        "dry_dlugosc": _liczba_calkowita("dry_dlugosc", u["dry_dlugosc"], 1, 10000),
        "dry_zakres": _liczba_calkowita("dry_zakres", u["dry_zakres"], -1, 10_000_000),
        "mirostat": _liczba_calkowita("mirostat", u["mirostat"], 0, 2),
        "mirostat_tau": _liczba("mirostat_tau", u["mirostat_tau"], 0, 100),
        "mirostat_eta": _liczba("mirostat_eta", u["mirostat_eta"], 0, 1),
        "typical_p": _liczba("typical_p", u["typical_p"], 0, 1),
        "top_n_sigma": _liczba("top_n_sigma", u["top_n_sigma"], -1, 100),
        "dynatemp_zakres": _liczba("dynatemp_zakres", u["dynatemp_zakres"], 0, 5),
        "dynatemp_wykladnik": _liczba("dynatemp_wykladnik", u["dynatemp_wykladnik"], 0, 100),
        "kolejnosc_samplerow": _samplery("kolejnosc_samplerow", u["kolejnosc_samplerow"]),
        "xtc_prawdopodobienstwo": _liczba("xtc_prawdopodobienstwo", u["xtc_prawdopodobienstwo"], 0, 1),
        "xtc_prog": _liczba("xtc_prog", u["xtc_prog"], 0, 1),
        "teksty_stopu": _teksty("teksty_stopu", u["teksty_stopu"]),
        "seed": _liczba_calkowita("seed", u["seed"], -1, 2**32 - 1),
        "rozumowanie": _rozumowanie("rozumowanie", u["rozumowanie"]),
    }


def sprawdz_nadpisania(dane):
    """Validates selected response settings fields (those changed by the user); returns only them."""
    if not isinstance(dane, dict):
        raise BladUstawien("oczekiwany obiekt z ustawieniami")
    pelne = sprawdz_odpowiedz({**DOMYSLNA_ODPOWIEDZ, **dane})
    return {pole: pelne[pole] for pole in dane}


def domyslna_odpowiedz(zalecenia):
    """The application's default values for a model, before the file's recommendations and the user's changes are applied."""
    domyslne = dict(DOMYSLNA_ODPOWIEDZ)
    if zalecenia:
        domyslne["kara_powtorzen"] = KARA_DLA_MODELU_Z_ZALECENIAMI
    return domyslne


def odpowiedz_modelu(nadpisania, zalecenia):
    """Response settings for a model and where each field comes from: the user's change
    ("twoje"), a recommendation from the model file ("model") or the application's default ("aplikacja")."""
    wartosci = {**domyslna_odpowiedz(zalecenia), **zalecenia, **nadpisania}
    zrodla = {pole: "twoje" if pole in nadpisania else "model" if pole in zalecenia else "aplikacja"
              for pole in DOMYSLNA_ODPOWIEDZ}
    return wartosci, zrodla


def _liczba_tekstem(w):
    return f"{w:g}"


def argumenty_llama_server(sciezka_modelu, ladowanie, port):
    """Arguments for llama-server (without the program name). The server listens only on 127.0.0.1."""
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
    if ladowanie["limit_rozumowania"] != -1:
        dodatkowe += ["--reasoning-budget", str(ladowanie["limit_rozumowania"])]
    if not ladowanie["kontekst_na_karcie"]:
        dodatkowe += ["--no-kv-offload"]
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
        # at this level the log says how many of the model's layers went to the graphics card
        "-lv", "4",
        *dodatkowe,
    ]


def parametry_zapytania(odpowiedz):
    """Request parameters for /v1/chat/completions; -1 means the server's value, so it is omitted."""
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
    for pole, nazwa in PARAMETRY_DODATKOWE.items():
        if odpowiedz[pole] != DOMYSLNA_ODPOWIEDZ[pole]:
            p[nazwa] = odpowiedz[pole]
    if odpowiedz["kolejnosc_samplerow"]:
        p["samplers"] = list(odpowiedz["kolejnosc_samplerow"])
    if odpowiedz["teksty_stopu"]:
        p["stop"] = list(odpowiedz["teksty_stopu"])
    if odpowiedz["maks_dlugosc"] != -1:
        p["max_tokens"] = odpowiedz["maks_dlugosc"]
    if odpowiedz["seed"] != -1:
        p["seed"] = odpowiedz["seed"]
    # passed to the model's chat template (enable_thinking, reasoning_effort)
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
    """Reads ustawienia.json; on the first run creates it with default values."""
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


def zmien_katalog_modeli(katalog_aplikacji, wartosc):
    """Writes a new models directory to ustawienia.json (the other fields stay as they are) and
    returns the settings read again. The directory must exist."""
    if not isinstance(wartosc, str) or not wartosc.strip() or len(wartosc) > 1000:
        raise BladUstawien("katalog_modeli: oczekiwana ścieżka folderu")
    wartosc = wartosc.strip().strip('"')
    try:
        istnieje = _sciezka(katalog_aplikacji, wartosc).is_dir()
    except (OSError, ValueError):
        istnieje = False
    if not istnieje:
        raise BladUstawien(f"Nie ma folderu {wartosc}.")
    plik = katalog_aplikacji / PLIK_USTAWIEN
    wczytaj_ustawienia(katalog_aplikacji)  # creates the file on the first run, rejects a damaged one
    dane = json.loads(plik.read_text(encoding="utf-8"))
    dane["katalog_modeli"] = wartosc
    zapisz_json_atomowo(plik, dane)
    return wczytaj_ustawienia(katalog_aplikacji)


def zapisz_json_atomowo(plik, dane):
    tymczasowy = plik.with_name(plik.name + ".tmp")
    tymczasowy.write_text(json.dumps(dane, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tymczasowy, plik)


class UstawieniaModeli:
    """Settings written by the application. A damaged file is moved aside and does not block startup.

    In the file: "profile" (for each model, the load settings and the response settings changed by
    the user), "instrukcja_domyslna", and "modele" and "odpowiedz" in the version 0.3 format.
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
    def _znane(dane, domyslne):
        # fields added by a newer version of the application are skipped, not treated as damage
        return {k: v for k, v in dane.items() if k in domyslne} if isinstance(dane, dict) else dane

    @classmethod
    def _wczytaj(cls, surowe):
        profile = {}
        if "profile" in surowe:
            for model, p in surowe["profile"].items():
                profile[str(model)] = {
                    "ladowanie": sprawdz_ladowanie(cls._znane(p.get("ladowanie", {}), DOMYSLNE_LADOWANIE)),
                    "odpowiedz": sprawdz_nadpisania(cls._znane(p.get("odpowiedz", {}), DOMYSLNA_ODPOWIEDZ))}
        else:
            # file from version 0.3: shared response settings; changed fields are carried over to the models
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
        do_pliku = {m: {**p, "ladowanie": {k: v for k, v in p["ladowanie"].items()
                                           if k not in POLA_LADOWANIA_OD_0_7 or v != DOMYSLNE_LADOWANIE[k]}}
                    for m, p in profile.items()}
        zapisz_json_atomowo(self._plik, {**self._dane, "profile": do_pliku, "modele": zgodne_0_3,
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
        """Changes only the given fields; None removes the change to a field (the recommended value returns)."""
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
