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
  i `ustawienia_modeli.json`, a dzienniki w `logi/` (`localmost.log` i `llama-server.log`).
  Wszystko leży w katalogu aplikacji (chyba że wskażesz inny katalog rozmów).

Internet jest potrzebny tylko do pobrania aplikacji, llama.cpp i plików modeli.

## Wymagania

- Windows, Linux albo macOS.
- Python 3.10 lub nowszy.
- llama.cpp (program `llama-server`).
- Model w formacie GGUF.

## Instalacja na Windows

1. **Python.** Zainstaluj Python ze strony https://www.python.org/downloads/ i w instalatorze zaznacz
   dodanie Pythona do zmiennej PATH. Sprawdzenie w PowerShell: `python --version`. Jeśli Windows nie
   rozpoznaje polecenia `python`, użyj `py` (instalator dodaje je osobno): `py --version`, `py uruchom.py`.
2. **llama.cpp.** Paczki dla Windows są na stronie https://github.com/ggml-org/llama.cpp/releases
   w wydaniach nazwanych literą „b” i numerem (np. `b13044`), w części **Assets**; wydanie oznaczone
   jako „Latest” może ich nie mieć. Rozpakuj paczkę do osobnego folderu, np. `C:\llama`, tak żeby
   `llama-server.exe` leżał bezpośrednio w tym folderze:
   - karta NVIDIA: dwie paczki w tej samej wersji CUDA, np. `llama-b13044-bin-win-cuda-12.4-x64.zip`
     i `cudart-llama-bin-win-cuda-12.4-x64.zip`. Trzy pliki z drugiej paczki (`cublas64_12.dll`,
     `cublasLt64_12.dll`, `cudart64_12.dll`) muszą leżeć w tym samym folderze co `llama-server.exe`,
     a nie w podfolderze: bez nich llama-server nie widzi karty i cały model liczy procesor.
     Sprawdzenie w PowerShell: `C:\llama\llama-server.exe --list-devices` pokazuje kartę jako `CUDA0`.
     Wersja CUDA w nazwie paczki nie może być wyższa niż „CUDA Version” w wyniku polecenia
     `nvidia-smi`; gdy jest, zaktualizuj sterownik karty albo wybierz paczkę ze starszą wersją CUDA;
   - karta AMD albo Intel: `llama-…-bin-win-vulkan-x64.zip`;
   - bez karty graficznej: `llama-…-bin-win-cpu-x64.zip`.
3. **LocalMost.** Zainstaluj Git for Windows (https://git-scm.com/install/windows), a potem
   w PowerShell pobierz repozytorium do `C:\LocalMost`, podając adres repozytorium z przycisku **Code**:
   ```
   cd C:\
   git clone ADRES-REPOZYTORIUM LocalMost
   ```
   Tak pobraną aplikację aktualizuje się dwuklikiem (część „Aktualizacja”). Można też pobrać ZIP
   (przycisk Code → Download ZIP) i rozpakować, ale wtedy każdą nową wersję trzeba pobierać ręcznie.
4. **Pierwsze uruchomienie.** Kliknij dwukrotnie plik `Uruchom LocalMost.pyw`. Aplikacja utworzy plik
   `ustawienia.json` i otworzy przeglądarkę. Jeśli nie zna jeszcze ścieżki do `llama-server`, pokaże
   komunikat na stronie.
5. **Ustawienia.** Zamknij aplikację przyciskiem **Zamknij aplikację** na stronie, otwórz
   `ustawienia.json` w Notatniku i wpisz ścieżki. W JSON zamiast `\` pisz `/` albo `\\`:
   ```json
   {
     "llama_server": "C:/llama/llama-server.exe",
     "katalog_modeli": "C:/Users/Ja/.lmstudio/models",
     "katalog_rozmow": "rozmowy",
     "port": 8765,
     "port_modelu": 8766
   }
   ```
   Potem uruchom aplikację ponownie dwuklikiem.

Na Linuksie i macOS uruchamia się ją poleceniem `python3 uruchom.py`.

## Uruchamianie

- **Dwuklik na `Uruchom LocalMost.pyw`**: aplikacja działa w tle, bez okna konsoli, i otwiera
  przeglądarkę. Ponowny dwuklik, gdy aplikacja już działa, tylko otwiera ją w przeglądarce.
  Do tego pliku możesz zrobić skrót na pulpicie. Pliki `.pyw` uruchamia program `pythonw.exe`
  z folderu instalacji Pythona; jeśli dwuklik otwiera plik w innym programie, ustaw dla plików
  `.pyw` otwieranie tym programem.
- **`python uruchom.py`** w PowerShell: to samo, ale z oknem konsoli, w którym widać komunikaty.
  Przydaje się, gdy coś nie działa.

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

Pod **Więcej ustawień ładowania**:

- *Rozmiar paczki (batch)*: ile fragmentów tekstu model przetwarza naraz przy czytaniu wiadomości
  (domyślnie 2048). Mniejsza wartość zajmuje mniej pamięci, ale wolniej czyta długie wiadomości.
- *Sposób wczytania pliku*: `automatycznie` (zwykle mapowanie pliku), mapowanie pliku (`mmap`),
  zwykłe wczytanie bez mapowania, trzymanie w RAM (`mlock`, system nie przenosi modelu na dysk)
  albo mapowanie i trzymanie w RAM.
- *Warstwy MoE na procesorze*: tylko dla modeli MoE (Mixture of Experts, np. z „A3B” w nazwie). Wagi
  ekspertów z tylu pierwszych warstw zostają w RAM i liczy je procesor, a reszta modelu idzie na kartę.
  Pozwala uruchomić model większy niż pamięć karty. `0` wyłącza.
- *Przesuwanie kontekstu po zapełnieniu*: gdy rozmowa wypełni cały kontekst, najstarsza część jest
  pomijana i model pisze dalej. Wyłączone: odpowiedź kończy się na końcu kontekstu.
- *RoPE: częstotliwość bazowa i skala*: dla zaawansowanych, do wydłużania kontekstu ponad ten, z którym
  model był trenowany; `0` oznacza wartość z pliku modelu.

**Ustawienia odpowiedzi** są osobne dla każdego modelu, zapisują się od razu po zmianie i działają od
następnej wiadomości. Wartość pola pochodzi z jednego z trzech miejsc, od najważniejszego:

1. Twoja zmiana (przy polu napis „zmienione”);
2. wartość zalecana przez autora modelu, zapisana w pliku modelu (napis „od autora”); nie każdy model
   ją ma;
3. wartość domyślna LocalMost (bez napisu). Wyjątek: gdy autor zapisał w pliku modelu zalecenia, ale bez
   kary za powtórzenia, kara jest wyłączona (`1`), bo tacy autorzy zwykle zakładają ją wyłączoną.

Puste pole usuwa Twoją zmianę tego pola, a przycisk **Przywróć zalecane** usuwa wszystkie Twoje zmiany
dla wybranego modelu.

- *Rozumowanie*: tylko dla modeli, które myślą przed odpowiedzią (np. Qwen3), jeśli szablon rozmowy
  w pliku modelu na to pozwala; dla innych modeli pola nie ma. *Jak ustawia model* nie zmienia niczego
  (w nawiasie poziom, który model wybiera sam). Niższy poziom, np. `low`, to krótsze myślenie i szybsza
  odpowiedź; najwyższy poziom każe modelowi sprawdzać wiele możliwości, przez co potrafi wyliczać
  przykłady bez końca. *Wyłączone* to odpowiedź bez myślenia. Lista poziomów pochodzi z pliku modelu.
- *Temperatura*: losowość odpowiedzi; mniej to odpowiedzi bardziej przewidywalne.
- *Maks. długość*: najwięcej fragmentów tekstu (tokenów) w jednej odpowiedzi; `-1` bez limitu.
- *Top K, Top P, Min P*: ograniczają, spośród ilu najbardziej prawdopodobnych słów model wybiera.
- *Kara za powtórzenia*: `1` wyłącza; więcej sprawia, że model rzadziej powtarza słowa z ostatniego
  fragmentu tekstu (domyślnie `1.1`). Wysokie wartości, np. `1.4`, karzą też przecinki i częste słowa,
  przez co tekst się psuje.
- *Zakres kary*: ile ostatnich tokenów sprawdza kara za powtórzenia (`-1` cały kontekst). Przy
  domyślnych `64` kara nie widzi powtórzonej dłuższej linijki ani akapitu.
- *Kara za obecność*: `0` wyłącza; obniża szansę każdego słowa, które już padło w odpowiedzi, bez względu
  na to, jak dawno. Część autorów zaleca ją przeciw zapętlaniu (np. Qwen: do `1.5`); wysoka wartość
  może mieszać języki.
- *Seed*: `-1` losowy; ta sama wartość daje powtarzalne odpowiedzi.

Pod **Więcej ustawień odpowiedzi**: *XTC* (z podanym prawdopodobieństwem odrzuca najbardziej oczywiste
słowa powyżej progu, żeby tekst był mniej schematyczny; `0` wyłącza) i *Teksty zatrzymania* (jeden
w linii; gdy model napisze taki tekst, odpowiedź się kończy).

**Instrukcja systemowa** to stałe polecenie dla modelu. Zapisuje się w bieżącej rozmowie i jest
zapamiętywana: każda nowa rozmowa zaczyna się od ostatnio wpisanej instrukcji. Stare rozmowy zachowują
swoją.

Gdy model się nie załaduje (np. za dużo warstw albo za długi kontekst na pamięć karty), pod przyciskami
pojawia się końcówka dziennika `llama-server` z przyczyną.

## Aktualizacja

Zamknij LocalMost i kliknij dwukrotnie `Aktualizuj.pyw`. Otworzy się okno, które pobierze nową
wersję z GitHuba (`git pull`) i pokaże, z jakiej wersji na jaką nastąpiła zmiana; zmiany opisuje
`CHANGELOG.md`. `Aktualizuj.pyw` uruchamia ten sam Python co `Uruchom LocalMost.pyw`, więc Python
nie musi być w zmiennej PATH. `Aktualizuj.bat` robi to samo, ale wymaga polecenia `py` albo `python`.
To jedyne działanie aplikacji, które łączy się z internetem, i dzieje się tylko po
dwukliku.

Rozmowy, ustawienia i dzienniki nie należą do repozytorium (są w `.gitignore`), więc aktualizacja
ich nie zmienia. Nie usuwaj folderu aplikacji: są w nim Twoje dane.

**Przejście z wersji pobranej jako ZIP.** Pobierz aplikację przez `git clone` do nowego folderu
(np. `C:\LocalMost-git`), przenieś do niego ze starego folderu `rozmowy\`, `ustawienia.json`
i `ustawienia_modeli.json`, a potem używaj nowego folderu (stary możesz zachować jako kopię).

## Zamykanie

Przycisk **Zamknij aplikację** na dole lewego panelu (albo Ctrl+C w oknie konsoli, jeśli aplikacja
działa przez `python uruchom.py`). Model jest wtedy zwalniany z pamięci.

Samo zamknięcie karty przeglądarki nie zamyka aplikacji: działa dalej w tle, a załadowany model
zajmuje pamięć karty graficznej. Wróć do niej dwuklikiem na `Uruchom LocalMost.pyw` i zamknij
przyciskiem.

## Rozwiązywanie problemów

- *„Port … jest zajęty”*: działa inny program na tym porcie, np. wcześniej uruchomiony ręcznie
  `llama-server`. Zamknij go albo zmień `port_modelu` w `ustawienia.json`.
- *Aplikacja nie startuje, bo port jest zajęty*: LocalMost działa już w innym oknie albo port zajmuje
  inny program; zmień `port` w `ustawienia.json`.
- *Pusta lista modeli*: sprawdź `katalog_modeli` w `ustawienia.json`.
- *Model ładuje się do RAM zamiast na kartę*: `llama-server.exe --list-devices` nie pokazuje karty.
  Najczęściej brakuje trzech plików z paczki `cudart` w folderze `llama-server.exe` (krok 2 instalacji).
- *Model pisze w kółko to samo albo wylicza bez końca*: kliknij **Przywróć zalecane**, żeby wrócić do
  ustawień autora modelu, i sprawdź na stronie modelu (Hugging Face) zalecaną temperaturę, Top K,
  Top P i Min P. Model, który myśli przed odpowiedzią, ustaw na niższy poziom *Rozumowania*, np. `low`.
  Jeśli to nie wystarczy, ustaw *Karę za obecność*, np. `1.0`–`1.5`. Nie podnoś kary za powtórzenia
  powyżej ok. `1.15`: wysoka kara psuje tekst, a dłuższych powtórzeń i tak nie widzi.
- *„python is not recognized…” („nie rozpoznano…”)*: Python nie jest w zmiennej PATH. Zamiast `python`
  wpisuj `py`, np. `py uruchom.py`, albo zainstaluj Python ponownie z zaznaczonym dodaniem do PATH.
  Do aktualizacji użyj `Aktualizuj.pyw`, który PATH nie potrzebuje.
- *Po dwukliku nic się nie dzieje*: komunikaty aplikacji są w `logi/localmost.log`; błąd startu
  pokazuje się też w okienku. Uruchom `python uruchom.py` w PowerShell, żeby zobaczyć komunikaty
  na bieżąco.

## Testy

```
python -m unittest discover -s tests
```

Test z prawdziwym `llama-server` uruchamia się po ustawieniu zmiennych `LLAMA_SERVER` (ścieżka do
programu) i `TEST_MODEL` (mały plik `.gguf`).
