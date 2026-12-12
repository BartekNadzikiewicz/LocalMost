"""Running llama-server with the selected model: one process at a time, only on 127.0.0.1."""

import http.client
import json
import os
import re
import socket
import subprocess
import threading
import time

from .konfiguracja import argumenty_llama_server

PLIK_LOGU = "llama-server.log"
LINIE_LOGU_W_BLEDZIE = 15
BRAK_MODELU = {"stan": "brak", "model": None, "ladowanie": None, "blad": None,
               "kontekst": None, "warstwy": None}


_zadanie_windows = None


def _powiaz_z_aplikacja(proces):
    """Windows: llama-server ends together with the application, also after the console window is closed.

    The process is put into a Job Object with the KILL_ON_JOB_CLOSE flag; the system closes
    the job when the application process ends. Does nothing on other systems.
    """
    global _zadanie_windows
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    class IoCounters(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class PodstawoweLimity(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class RozszerzoneLimity(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", PodstawoweLimity),
                    ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                                 wintypes.DWORD]
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    if _zadanie_windows is None:
        zadanie = kernel32.CreateJobObjectW(None, None)
        if not zadanie:
            return
        limity = RozszerzoneLimity()
        limity.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel32.SetInformationJobObject(zadanie, 9, ctypes.byref(limity),
                                                ctypes.sizeof(limity)):
            return
        _zadanie_windows = zadanie
    kernel32.AssignProcessToJobObject(_zadanie_windows, wintypes.HANDLE(int(proces._handle)))


def _port_zajety(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _zdrowie(port):
    """True when llama-server responds that the model is ready. No proxy: a direct connection."""
    try:
        polaczenie = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        polaczenie.request("GET", "/health")
        kod = polaczenie.getresponse().status
        polaczenie.close()
        return kod == 200
    except OSError:
        return False


def _kontekst(port):
    """The context length of one conversation (in tokens) with which llama-server actually loaded
    the model; None when the server does not report it."""
    try:
        polaczenie = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        polaczenie.request("GET", "/props")
        odpowiedz = polaczenie.getresponse()
        tresc = odpowiedz.read(5_000_000)
        polaczenie.close()
        n = json.loads(tresc)["default_generation_settings"]["n_ctx"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None


class SerwerModelu:
    def __init__(self, katalog_logow, port):
        self._katalog_logow = katalog_logow
        self.port = port
        self._blokada = threading.RLock()
        self._proces = None
        self._numer = 0  # every load has a number; the watcher of an old process backs off
        self._stan = dict(BRAK_MODELU)

    def stan(self):
        with self._blokada:
            return dict(self._stan)

    def _ustaw(self, numer, **zmiany):
        with self._blokada:
            if numer == self._numer:
                self._stan.update(zmiany)

    def _koncowka_logu(self):
        try:
            tekst = (self._katalog_logow / PLIK_LOGU).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        return "\n".join(tekst.strip().splitlines()[-LINIE_LOGU_W_BLEDZIE:])

    def _warstwy(self):
        """How many of the model's layers llama-server put on the graphics card, from its log:
        {"na_karcie": n, "wszystkie": m}; None when the log does not say."""
        try:
            tekst = (self._katalog_logow / PLIK_LOGU).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        trafienia = re.findall(r"offloaded (\d+)/(\d+) layers to GPU", tekst)
        if not trafienia:
            return None
        na_karcie, wszystkie = map(int, trafienia[-1])
        return {"na_karcie": na_karcie, "wszystkie": wszystkie}

    def zaladuj(self, polecenie, sciezka_modelu, model, ladowanie):
        """Stops the current model and starts llama-server with the new one. Does not wait for loading to finish."""
        with self._blokada:
            self._zatrzymaj_proces()
            self._numer += 1
            numer = self._numer
            self._stan = {"stan": "ladowanie", "model": model, "ladowanie": dict(ladowanie),
                          "blad": None, "kontekst": None, "warstwy": None}
            if _port_zajety(self.port):
                self._stan.update(stan="blad", blad=(
                    f"Port {self.port} jest zajęty przez inny program (może llama-server "
                    "uruchomiony wcześniej ręcznie). Zamknij go albo zmień port_modelu "
                    "w ustawienia.json."))
                return
            self._katalog_logow.mkdir(parents=True, exist_ok=True)
            argumenty = argumenty_llama_server(sciezka_modelu, ladowanie, self.port)
            flagi = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            with open(self._katalog_logow / PLIK_LOGU, "w", encoding="utf-8") as log:
                log.write("argumenty: " + " ".join(argumenty) + "\n")
                log.flush()
                try:
                    self._proces = subprocess.Popen(
                        list(polecenie) + argumenty, stdout=log, stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL, creationflags=flagi)
                except OSError as e:
                    self._stan.update(stan="blad", blad=(
                        f"Nie udało się uruchomić {polecenie[0]}: {e}. "
                        "Sprawdź llama_server w ustawienia.json."))
                    return
            proces = self._proces
            try:
                _powiaz_z_aplikacja(proces)
            except (OSError, AttributeError, ValueError):
                pass  # without the link the model is still unloaded when the application closes normally
        threading.Thread(target=self._obserwuj, args=(numer, proces), daemon=True).start()

    def _obserwuj(self, numer, proces):
        gotowy = False
        while True:
            with self._blokada:
                if numer != self._numer:
                    return
            kod = proces.poll()
            if kod is not None:
                powod = "zakończył pracę" if gotowy else "zakończył pracę podczas ładowania"
                self._ustaw(numer, stan="blad", blad=(
                    f"llama-server {powod} (kod {kod}). Końcówka logu:\n{self._koncowka_logu()}"))
                return
            if not gotowy and _zdrowie(self.port):
                gotowy = True
                self._ustaw(numer, stan="gotowy", kontekst=_kontekst(self.port), warstwy=self._warstwy())
            time.sleep(0.2 if not gotowy else 1.0)

    def _zatrzymaj_proces(self):
        proces, self._proces = self._proces, None
        if proces is None or proces.poll() is not None:
            return
        proces.terminate()
        try:
            proces.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proces.kill()
            proces.wait(timeout=10)

    def zwolnij(self):
        with self._blokada:
            self._numer += 1
            self._zatrzymaj_proces()
            self._stan = dict(BRAK_MODELU)
