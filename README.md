# LocalMost

Prosta aplikacja w przeglądarce do rozmowy i pisania z modelem językowym uruchomionym na własnym
komputerze. Model uruchamia [llama.cpp](https://github.com/ggml-org/llama.cpp) (program `llama-server`),
a LocalMost daje do niego okno rozmowy, listę zapisanych rozmów i ustawienia modelu.

## Co zostaje na komputerze

- LocalMost i `llama-server` przyjmują połączenia tylko z tego komputera (adres 127.0.0.1).
- Strona nie pobiera niczego z internetu: przeglądarka dostaje zakaz ładowania zasobów spoza aplikacji
  (nagłówek Content-Security-Policy).
- Aplikacja używa tylko biblioteki standardowej Pythona, bez dodatkowych pakietów.
- Rozmowy są zapisywane jako pliki JSON w katalogu `rozmowy/`, ustawienia w `ustawienia.json`
  i `ustawienia_modeli.json`, a dziennik `llama-server` w `logi/llama-server.log`.
  Wszystko leży w katalogu aplikacji (chyba że wskażesz inny katalog rozmów).

Internet jest potrzebny tylko do pobrania aplikacji, llama.cpp i plików modeli.

## Wymagania

- Windows, Linux albo macOS.
- Python 3.10 lub nowszy.
- llama.cpp (program `llama-server`).
- Model w formacie GGUF.

## Instalacja na Windows

1. **Python.** Zainstaluj Python ze strony https://www.python.org/downloads/ i w instalatorze zaznacz
   dodanie Pythona do zmiennej PATH. Sprawdzenie w PowerShell: `python --version`.
2. **llama.cpp.** Ze strony https://github.com/ggml-org/llama.cpp/releases pobierz paczkę dla
   Windows i rozpakuj ją do osobnego folderu, np. `C:\llama`:
   - karta NVIDIA: `llama-…-bin-win-cuda-…-x64.zip` oraz `cudart-llama-bin-win-cuda-…-x64.zip`
     w tej samej wersji CUDA, rozpakowane do tego samego folderu (gdy wersja 13.x nie startuje,
     spróbuj 12.x, zgodnej ze starszymi sterownikami);
   - karta AMD albo Intel: `llama-…-bin-win-vulkan-x64.zip`;
   - bez karty graficznej: `llama-…-bin-win-cpu-x64.zip`.
3. **LocalMost.** Pobierz to repozytorium (przycisk Code → Download ZIP albo `git clone`)
   i rozpakuj, np. do `C:\LocalMost`.
4. **Pierwsze uruchomienie.** W PowerShell:
   ```
   cd C:\LocalMost
   python uruchom.py
   ```
   Aplikacja utworzy plik `ustawienia.json` i otworzy przeglądarkę. Jeśli nie zna jeszcze ścieżki do
   `llama-server`, pokaże komunikat na stronie.
5. **Ustawienia.** Zamknij aplikację (Ctrl+C w oknie PowerShell), otwórz `ustawienia.json` w Notatniku
   i wpisz ścieżki. W JSON zamiast `\` pisz `/` albo `\\`:
   ```json
   {
     "llama_server": "C:/llama/llama-server.exe",
     "katalog_modeli": "C:/Users/Ja/.lmstudio/models",
     "katalog_rozmow": "rozmowy",
     "port": 8765,
     "port_modelu": 8766
   }
   ```
   Potem uruchom aplikację ponownie: `python uruchom.py`.

Na Linuksie i macOS kroki są takie same; polecenie to `python3 uruchom.py`.

## Modele

Modele w formacie GGUF publikuje się w serwisie https://huggingface.co (wyszukaj nazwę modelu
z dopiskiem `GGUF`, np. `Qwen3 8B GGUF`). Pobierz wybrany plik `.gguf` do katalogu modeli; LocalMost
przeszukuje go razem z podkatalogami, więc pasuje też katalog modeli z LM Studio (jego położenie
pokazuje LM Studio w zakładce z pobranymi modelami). Nowy plik pojawia się na liście po odświeżeniu
strony.

Pomijane są pliki `mmproj…` (dodatki do obrazów) i dalsze części modeli podzielonych na kilka plików
(`…-00002-of-00003.gguf`); taki model wybiera się przez pierwszą część.

## Ustawienia

**Ustawienia ładowania** zapamiętywane są osobno dla każdego modelu. Zmiana działa po kliknięciu
**Załaduj**, bo model ładuje się wtedy od nowa.

- *Warstwy na karcie graficznej*: `auto` (dobiera llama.cpp), `all` albo liczba warstw. Więcej warstw
  na karcie to szybsze odpowiedzi i więcej zajętej pamięci karty.
- *Długość kontekstu*: ile tekstu (rozmowa razem z odpowiedzią) model widzi naraz; `0` oznacza wartość
  zapisaną w pliku modelu. Dłuższy kontekst zajmuje więcej pamięci.
- *Wątki procesora*: `-1` oznacza automatycznie.
- *Flash attention*: szybsze liczenie z mniejszym zużyciem pamięci; `auto`, włączone albo wyłączone.
- *Typ pamięci kontekstu K i V*: `f16` to pełna jakość; `q8_0` i niższe zmniejszają pamięć kontekstu
  kosztem jakości.

**Ustawienia odpowiedzi** zapisują się od razu po zmianie i działają od następnej wiadomości:
temperatura (losowość), maksymalna długość odpowiedzi (`-1` bez limitu), Top K, Top P, Min P, kara za
powtórzenia i seed (`-1` losowy; ta sama wartość daje powtarzalne odpowiedzi).

**Instrukcja systemowa** to stałe polecenie dla modelu, zapisywane w bieżącej rozmowie.

Gdy model się nie załaduje (np. za dużo warstw albo za długi kontekst na pamięć karty), pod przyciskami
pojawia się końcówka dziennika `llama-server` z przyczyną.

## Zamykanie

Ctrl+C w oknie, w którym działa aplikacja. Model jest wtedy zwalniany z pamięci.

## Rozwiązywanie problemów

- *„Port … jest zajęty”*: działa inny program na tym porcie, np. wcześniej uruchomiony ręcznie
  `llama-server`. Zamknij go albo zmień `port_modelu` w `ustawienia.json`.
- *Aplikacja nie startuje, bo port jest zajęty*: LocalMost działa już w innym oknie albo port zajmuje
  inny program; zmień `port` w `ustawienia.json`.
- *Pusta lista modeli*: sprawdź `katalog_modeli` w `ustawienia.json`.

## Testy

```
python -m unittest discover -s tests
```

Test z prawdziwym `llama-server` uruchamia się po ustawieniu zmiennych `LLAMA_SERVER` (ścieżka do
programu) i `TEST_MODEL` (mały plik `.gguf`).
