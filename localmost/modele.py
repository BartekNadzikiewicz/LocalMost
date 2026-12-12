"""Finding GGUF model files in the models directory (also in subdirectories, as in LM Studio)."""

import re
from pathlib import Path

_CZESC = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$", re.IGNORECASE)


def _czy_model(plik):
    nazwa = plik.name.lower()
    if not nazwa.endswith(".gguf") or nazwa.startswith("mmproj"):
        return False
    czesc = _CZESC.search(plik.name)
    return czesc is None or int(czesc.group(1)) == 1


def _rozmiar(plik):
    czesc = _CZESC.search(plik.name)
    if czesc is None:
        return plik.stat().st_size
    przedrostek = plik.name[: czesc.start()]
    return sum(p.stat().st_size for p in plik.parent.iterdir()
               if p.name.startswith(przedrostek) and _CZESC.search(p.name))


def znajdz(katalog):
    """List of models: identifier (relative path with forward slashes), file name, size in bytes."""
    if not katalog.is_dir():
        return []
    wynik = []
    for plik in katalog.rglob("*"):
        if plik.is_file() and _czy_model(plik):
            wynik.append({
                "id": plik.relative_to(katalog).as_posix(),
                "nazwa": plik.name,
                "rozmiar": _rozmiar(plik),
            })
    return sorted(wynik, key=lambda m: m["id"].lower())


def sciezka(katalog, identyfikator):
    """The model's path, only when the identifier is on the list of found models."""
    if not identyfikator or ".." in Path(identyfikator).parts:
        return None
    kandydat = katalog / Path(identyfikator)
    if not kandydat.is_file() or not _czy_model(kandydat):
        return None
    try:
        kandydat.resolve().relative_to(katalog.resolve())
    except ValueError:
        return None
    return kandydat
