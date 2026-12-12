import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from localmost import aktualizacja


def git(katalog, *argumenty):
    subprocess.run(["git", "-C", str(katalog), *argumenty], check=True, capture_output=True)


def ustaw_tozsamosc(katalog):
    git(katalog, "config", "user.name", "Test")
    git(katalog, "config", "user.email", "test@example.invalid")
    git(katalog, "config", "commit.gpgsign", "false")


def zapisz_wersje(katalog, wersja):
    (katalog / "localmost").mkdir(exist_ok=True)
    (katalog / "localmost" / "__init__.py").write_text(f'WERSJA = "{wersja}"\n', encoding="utf-8")


class TestAktualizacja(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        d = Path(self._tmp.name)
        self.zrodlo = d / "zrodlo"
        self.zrodlo.mkdir()
        git(self.zrodlo, "init", "-q", "-b", "main")
        ustaw_tozsamosc(self.zrodlo)
        zapisz_wersje(self.zrodlo, "0.2.0")
        (self.zrodlo / ".gitignore").write_text("rozmowy/\nustawienia.json\n", encoding="utf-8")
        git(self.zrodlo, "add", "-A")
        git(self.zrodlo, "commit", "-q", "-m", "0.2.0")
        self.aplikacja = d / "aplikacja"
        subprocess.run(["git", "clone", "-q", str(self.zrodlo), str(self.aplikacja)], check=True)
        ustaw_tozsamosc(self.aplikacja)
        self.komunikaty = []

    def tearDown(self):
        self._tmp.cleanup()

    def uruchom(self):
        with mock.patch.object(aktualizacja, "dziala_juz", return_value=False):
            return aktualizacja.aktualizuj(self.aplikacja, self.komunikaty.append)

    def tekst(self):
        return "\n".join(self.komunikaty)

    def nowa_wersja_w_zrodle(self, wersja="0.3.0"):
        zapisz_wersje(self.zrodlo, wersja)
        git(self.zrodlo, "commit", "-q", "-am", wersja)

    def test_aktualizuje_i_zachowuje_dane_uzytkownika(self):
        (self.aplikacja / "rozmowy").mkdir()
        (self.aplikacja / "rozmowy" / "r.json").write_text("{}", encoding="utf-8")
        (self.aplikacja / "ustawienia.json").write_text('{"port": 8765}', encoding="utf-8")
        self.nowa_wersja_w_zrodle()
        self.assertEqual(self.uruchom(), 0)
        self.assertIn("0.2.0", self.tekst())
        self.assertIn("0.3.0", self.tekst())
        self.assertIn('"0.3.0"', (self.aplikacja / "localmost" / "__init__.py").read_text())
        self.assertTrue((self.aplikacja / "rozmowy" / "r.json").exists())
        self.assertTrue((self.aplikacja / "ustawienia.json").exists())

    def test_brak_nowej_wersji(self):
        self.assertEqual(self.uruchom(), 0)
        self.assertIn("najnowszą wersję", self.tekst())

    def test_folder_nie_z_git_clone(self):
        zwykly = Path(self._tmp.name) / "z-zipa"
        zwykly.mkdir()
        zapisz_wersje(zwykly, "0.2.0")
        with mock.patch.object(aktualizacja, "dziala_juz", return_value=False):
            kod = aktualizacja.aktualizuj(zwykly, self.komunikaty.append)
        self.assertEqual(kod, 1)
        self.assertIn("git clone", self.tekst())

    def test_brak_programu_git(self):
        with mock.patch.object(aktualizacja.shutil, "which", return_value=None):
            self.assertEqual(self.uruchom(), 1)
        self.assertIn("git-scm.com", self.tekst())

    def test_dzialajaca_aplikacja_blokuje_aktualizacje(self):
        self.nowa_wersja_w_zrodle()
        with mock.patch.object(aktualizacja, "dziala_juz", return_value=True):
            kod = aktualizacja.aktualizuj(self.aplikacja, self.komunikaty.append)
        self.assertEqual(kod, 1)
        self.assertIn("Zamknij aplikację", self.tekst())
        self.assertIn('"0.2.0"', (self.aplikacja / "localmost" / "__init__.py").read_text())

    def test_port_z_ustawien(self):
        (self.aplikacja / "ustawienia.json").write_text('{"port": 9123}', encoding="utf-8")
        with mock.patch.object(aktualizacja, "dziala_juz", return_value=False) as dziala:
            aktualizacja.aktualizuj(self.aplikacja, self.komunikaty.append)
        dziala.assert_called_once_with(9123)

    def test_zmieniony_plik_aplikacji_nie_jest_nadpisywany(self):
        zapisz_wersje(self.aplikacja, "zmienione-recznie")
        self.nowa_wersja_w_zrodle()
        self.assertEqual(self.uruchom(), 1)
        self.assertIn("zmienione-recznie", (self.aplikacja / "localmost" / "__init__.py").read_text())
        self.assertIn("zmieniony", self.tekst())


class TestDwuklik(unittest.TestCase):
    """Aktualizuj.pyw: Python from a double-click (pythonw), without the PATH variable."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_nowe_okno_konsoli_przez_python_obok_pythonw(self):
        (self.d / "python.exe").write_bytes(b"")
        with mock.patch.object(aktualizacja, "_windows", return_value=True), \
                mock.patch.object(aktualizacja.sys, "executable", str(self.d / "pythonw.exe")), \
                mock.patch.object(aktualizacja.subprocess, "Popen") as popen, \
                mock.patch.object(aktualizacja, "aktualizuj") as wlasciwa:
            self.assertEqual(aktualizacja.z_dwukliku(Path("C:/LocalMost")), 0)
        argumenty, opcje = popen.call_args
        self.assertEqual(argumenty[0], [str(self.d / "python.exe"),
                                        str(Path("C:/LocalMost") / "aktualizuj.py"), "--czekaj"])
        self.assertEqual(opcje["creationflags"], getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
        wlasciwa.assert_not_called()

    def test_bez_python_exe_wynik_w_okienku(self):
        with mock.patch.object(aktualizacja, "_windows", return_value=True), \
                mock.patch.object(aktualizacja.sys, "executable", str(self.d / "pythonw.exe")), \
                mock.patch.object(aktualizacja.subprocess, "Popen") as popen, \
                mock.patch.object(aktualizacja, "aktualizuj",
                                  side_effect=lambda k, pisz: pisz("Masz najnowszą wersję (0.6.0).") or 0), \
                mock.patch.object(aktualizacja, "_okno") as okno:
            self.assertEqual(aktualizacja.z_dwukliku(self.d), 0)
        popen.assert_not_called()
        okno.assert_called_once_with("Masz najnowszą wersję (0.6.0).", blad=False)

    def test_plik_do_dwukliku_wywoluje_aktualizacje(self):
        tekst = (Path(__file__).parent.parent / "Aktualizuj.pyw").read_text(encoding="utf-8")
        self.assertIn("z_dwukliku(Path(__file__).resolve().parent)", tekst)


if __name__ == "__main__":
    unittest.main()
