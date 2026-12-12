import tempfile
import unittest
from pathlib import Path

from localmost import rozmowy


class TestRozmowy(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.katalog = Path(self._tmp.name) / "rozmowy"
        self.r = rozmowy.Rozmowy(self.katalog)

    def tearDown(self):
        self._tmp.cleanup()

    def test_nowa_rozmowa(self):
        nowa = self.r.utworz()
        self.assertRegex(nowa["id"], rozmowy.WZOR_ID)
        self.assertEqual(nowa["wiadomosci"], [])
        self.assertTrue((self.katalog / (nowa["id"] + ".json")).exists())

    def test_zapis_odczyt_lista(self):
        a = self.r.utworz()
        b = self.r.utworz()
        self.r.zapisz(a["id"], {"tytul": "Pierwsza", "instrukcja_systemowa": "Pisz krótko.",
                                "wiadomosci": [{"rola": "user", "tresc": "Cześć"},
                                               {"rola": "assistant", "tresc": "Hej",
                                                "rozumowanie": "..."}]})
        odczyt = self.r.wczytaj(a["id"])
        self.assertEqual(odczyt["tytul"], "Pierwsza")
        self.assertEqual(odczyt["wiadomosci"][1]["rozumowanie"], "...")
        lista = self.r.lista()
        self.assertEqual(lista[0]["id"], a["id"])  # most recently changed on top
        self.assertEqual({x["id"] for x in lista}, {a["id"], b["id"]})
        self.assertNotIn("wiadomosci", lista[0])

    def test_usun(self):
        a = self.r.utworz()
        self.assertTrue(self.r.usun(a["id"]))
        self.assertIsNone(self.r.wczytaj(a["id"]))
        self.assertFalse(self.r.usun(a["id"]))

    def test_zly_identyfikator(self):
        for zly in ["../ustawienia", "a/b", "", "x" * 100, "ABC", "a.json"]:
            with self.subTest(zly=zly):
                self.assertIsNone(self.r.wczytaj(zly))
                self.assertFalse(self.r.usun(zly))
                with self.assertRaises(rozmowy.BladRozmowy):
                    self.r.zapisz(zly, {"wiadomosci": []})

    def test_zapis_nieistniejacej(self):
        with self.assertRaises(rozmowy.BladRozmowy):
            self.r.zapisz("20261207-120000-abcd", {"wiadomosci": []})

    def test_zla_tresc(self):
        a = self.r.utworz()
        zle = [{"wiadomosci": "x"}, {"wiadomosci": [{"rola": "root", "tresc": "x"}]},
               {"wiadomosci": [{"rola": "user", "tresc": 5}]}, {"tytul": 3, "wiadomosci": []},
               {"wiadomosci": [], "obce": 1}]
        for z in zle:
            with self.subTest(z=z):
                with self.assertRaises(rozmowy.BladRozmowy):
                    self.r.zapisz(a["id"], z)

    def test_statystyki_odpowiedzi(self):
        a = self.r.utworz()
        s = {"tokeny": 367, "tokeny_na_s": 60.78, "tokeny_zapytania": 7080, "pierwszy_token_s": 1.2,
             "czas_s": 7.3, "kontekst": 10240, "koniec": "model"}
        self.r.zapisz(a["id"], {"wiadomosci": [{"rola": "user", "tresc": "x"},
                                               {"rola": "assistant", "tresc": "y", "statystyki": s}]})
        self.assertEqual(self.r.wczytaj(a["id"])["wiadomosci"][1]["statystyki"], s)
        self.r.zapisz(a["id"], {"wiadomosci": [{"rola": "assistant", "tresc": "y", "statystyki": {}}]})
        zle = ["x", {"obce": 1}, {"tokeny": "dużo"}, {"tokeny": True}, {"tokeny": -1},
               {"tokeny_na_s": float("inf")}, {"koniec": "<b>x</b>"}, {"koniec": 5}, {"koniec": ["model"]}]
        for z in zle:
            with self.subTest(z=z), self.assertRaises(rozmowy.BladRozmowy):
                self.r.zapisz(a["id"], {"wiadomosci": [{"rola": "assistant", "tresc": "y", "statystyki": z}]})

    def test_uszkodzony_plik_pomijany_na_liscie(self):
        a = self.r.utworz()
        (self.katalog / "20000101-000000-zzzz.json").write_text("{zle", encoding="utf-8")
        self.assertEqual([x["id"] for x in self.r.lista()], [a["id"]])


if __name__ == "__main__":
    unittest.main()
