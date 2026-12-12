import struct
import tempfile
import unittest
from pathlib import Path

from localmost import gguf

TYP = {"u32": 4, "i32": 5, "f32": 6, "bool": 7, "str": 8, "tablica": 9, "u64": 10, "f64": 12}


def _tekst(t):
    b = t.encode("utf-8")
    return struct.pack("<Q", len(b)) + b


def _wartosc(typ, w):
    if typ == "str":
        return _tekst(w)
    if typ == "tablica":
        typ_elementu, elementy = w
        tresc = b"".join(_wartosc(typ_elementu, e) for e in elementy)
        return struct.pack("<IQ", TYP[typ_elementu], len(elementy)) + tresc
    return struct.pack({"u32": "<I", "i32": "<i", "f32": "<f", "bool": "<?", "u64": "<Q",
                        "f64": "<d"}[typ], w)


def plik_gguf(katalog, wpisy, nazwa="m.gguf", wersja=3):
    """wpisy: a list of (key, type, value)."""
    tresc = b"GGUF" + struct.pack("<IQQ", wersja, 0, len(wpisy))
    for klucz, typ, w in wpisy:
        tresc += _tekst(klucz) + struct.pack("<I", TYP[typ]) + _wartosc(typ, w)
    plik = Path(katalog) / nazwa
    plik.write_bytes(tresc + b"\0" * 64)
    return plik


class TestZalecenia(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = self._tmp.name
        gguf.zalecenia.cache_clear()

    def tearDown(self):
        self._tmp.cleanup()

    def test_odczytuje_zalecenia_autora(self):
        plik = plik_gguf(self.d, [
            ("general.architecture", "str", "llama"),
            ("tokenizer.ggml.tokens", "tablica", ("str", ["a", "bb", "ccc"] * 1000)),
            ("tokenizer.ggml.scores", "tablica", ("f32", [0.5] * 100)),
            ("general.sampling.temp", "f32", 0.6),
            ("general.sampling.top_k", "i32", 20),
            ("general.sampling.top_p", "f32", 0.95),
            ("general.sampling.min_p", "f32", 0.0),
            ("general.sampling.penalty_repeat", "f32", 1.05),
            ("general.sampling.penalty_last_n", "u32", 128),
            ("general.sampling.xtc_probability", "f32", 0.5),
            ("general.sampling.xtc_threshold", "f64", 0.1),
            ("general.sampling.mirostat", "i32", 0),
        ])
        z = gguf.zalecenia(plik)
        self.assertEqual(set(z), {"temperatura", "top_k", "top_p", "min_p", "kara_powtorzen",
                                  "zakres_kary", "xtc_prawdopodobienstwo", "xtc_prog"})
        self.assertAlmostEqual(z["temperatura"], 0.6, places=5)
        self.assertEqual(z["top_k"], 20)
        self.assertAlmostEqual(z["kara_powtorzen"], 1.05, places=5)
        self.assertEqual(z["zakres_kary"], 128)
        self.assertIsInstance(z["temperatura"], float)
        self.assertEqual(str(z["temperatura"]), "0.6")  # without float32 noise, e.g. 0.6000000238

    def test_wartosci_zapisane_jako_tekst(self):
        plik = plik_gguf(self.d, [("general.sampling.temp", "str", "0.7"),
                                  ("general.sampling.top_k", "str", "40")])
        self.assertEqual(gguf.zalecenia(plik), {"temperatura": 0.7, "top_k": 40})

    def test_model_bez_zalecen(self):
        plik = plik_gguf(self.d, [("general.architecture", "str", "llama"),
                                  ("general.name", "str", "Test")])
        self.assertEqual(gguf.zalecenia(plik), {})

    def test_wartosci_spoza_zakresu_pomijane(self):
        plik = plik_gguf(self.d, [("general.sampling.temp", "f32", -3.0),
                                  ("general.sampling.top_p", "f32", 7.0),
                                  ("general.sampling.top_k", "str", "dużo"),
                                  ("general.sampling.min_p", "f32", 0.1)])
        self.assertEqual(set(gguf.zalecenia(plik)), {"min_p"})

    def test_uszkodzone_pliki_nie_przerywaja_pracy(self):
        przypadki = {
            "nie-gguf.gguf": b"to nie jest model",
            "obciety.gguf": plik_gguf(self.d, [("general.sampling.temp", "f32", 0.6)]
                                      ).read_bytes()[:30],
            "pusty.gguf": b"",
            "ogromna-dlugosc.gguf": b"GGUF" + struct.pack("<IQQ", 3, 0, 1) + struct.pack("<Q", 2**62),
            "zly-typ.gguf": b"GGUF" + struct.pack("<IQQ", 3, 0, 1) + _tekst("x") + struct.pack("<I", 99),
        }
        for nazwa, tresc in przypadki.items():
            with self.subTest(nazwa=nazwa):
                plik = Path(self.d) / nazwa
                plik.write_bytes(tresc)
                self.assertEqual(gguf.zalecenia(plik), {})
        self.assertEqual(gguf.zalecenia(Path(self.d) / "nie-ma.gguf"), {})

    def test_opcje_rozumowania_z_szablonu_rozmowy(self):
        szablon = ("{%- set reasoning_effort = reasoning_effort|default('xhigh') %}"
                   "{%- if reasoning_effort not in ('xhigh', 'medium', 'low') %}{{ raise_exception('x') }}"
                   "{%- endif %}{%- if reasoning_effort == 'low' %}krótko{% endif %}"
                   "{%- if enable_thinking is defined and enable_thinking is false %}{% endif %}")
        plik = plik_gguf(self.d, [("general.sampling.temp", "f32", 1.0),
                                  ("tokenizer.ggml.tokens", "tablica", ("str", ["a"] * 100)),
                                  ("tokenizer.chat_template", "str", szablon)])
        self.assertEqual(gguf.rozumowanie(plik),
                         {"poziomy": ["low", "medium", "xhigh"], "domyslny": "xhigh", "wylaczanie": True})
        self.assertEqual(gguf.zalecenia(plik), {"temperatura": 1.0})

    def test_opcje_rozumowania_rozne_szablony(self):
        o = gguf.opcje_rozumowania
        # level inserted into the text without a list of allowed values
        self.assertEqual(o('{%- if not reasoning_effort is defined %}{%- set reasoning_effort = "medium" %}'
                           '{%- endif %}Reasoning: {{ reasoning_effort }}'),
                         {"poziomy": ["low", "medium", "high"], "domyslny": "medium", "wylaczanie": False})
        self.assertEqual(o("{% if enable_thinking is false %}{% endif %}"),
                         {"poziomy": [], "domyslny": None, "wylaczanie": True})
        self.assertEqual(o("{{ messages }}"), gguf.BRAK_ROZUMOWANIA)
        self.assertEqual(o(None), gguf.BRAK_ROZUMOWANIA)
        self.assertEqual(o("{% if reasoning_effort == 'Zły poziom; rm' %}{% endif %}")["poziomy"],
                         ["low", "medium", "high"])

    def test_dozwolone_rozumowanie(self):
        opcje = {"poziomy": ["low"], "domyslny": None, "wylaczanie": False}
        self.assertTrue(gguf.dozwolone_rozumowanie("", opcje))
        self.assertTrue(gguf.dozwolone_rozumowanie("low", opcje))
        self.assertFalse(gguf.dozwolone_rozumowanie("high", opcje))
        self.assertFalse(gguf.dozwolone_rozumowanie("wylaczone", opcje))
        self.assertTrue(gguf.dozwolone_rozumowanie("wylaczone", {**opcje, "wylaczanie": True}))

    def test_model_bez_szablonu_i_uszkodzony_plik(self):
        plik = plik_gguf(self.d, [("general.name", "str", "x")])
        self.assertEqual(gguf.rozumowanie(plik), gguf.BRAK_ROZUMOWANIA)
        zly = Path(self.d) / "zly.gguf"
        zly.write_bytes(b"nie gguf")
        self.assertEqual(gguf.rozumowanie(zly), gguf.BRAK_ROZUMOWANIA)

    def test_zmieniony_plik_czytany_ponownie(self):
        plik = plik_gguf(self.d, [("general.sampling.temp", "f32", 0.6)])
        self.assertIn("temperatura", gguf.zalecenia(plik))
        plik_gguf(self.d, [("general.sampling.top_k", "i32", 30), ("general.name", "str", "dłuższy")])
        self.assertEqual(gguf.zalecenia(plik), {"top_k": 30})


if __name__ == "__main__":
    unittest.main()
