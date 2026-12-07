# Historia zmian

Format: [Keep a Changelog](https://keepachangelog.com/pl/1.1.0/), numeracja:
[Semantic Versioning](https://semver.org/lang/pl/).

## [0.6.0] - 2026-12-07

### Dodane
- Aktualizacja dwuklikiem na `Aktualizuj.pyw`: działa tym samym Pythonem co `Uruchom LocalMost.pyw`,
  więc nie wymaga Pythona w zmiennej PATH ani polecenia `py`.

## [0.5.1] - 2026-12-07

### Naprawione
- `Aktualizuj.bat` działa także wtedy, gdy Python nie jest w zmiennej PATH: najpierw używa polecenia
  `py`, potem `python`, a gdy nie ma żadnego, mówi, skąd pobrać Pythona.

## [0.5.0] - 2026-12-07

### Dodane
- Ustawienie *Rozumowanie* dla modeli, które myślą przed odpowiedzią: poziom rozumowania albo
  wyłączenie rozumowania. Dostępne poziomy pochodzą z szablonu rozmowy w pliku modelu.
- *Kara za obecność* (presence penalty) w ustawieniach odpowiedzi.

### Zmienione
- Gdy plik modelu zawiera zalecenia autora, ale bez kary za powtórzenia, kara jest wyłączona (1.0)
  zamiast domyślnej 1.1.
- Opis rozwiązywania problemu zapętlania w README.

## [0.4.0] - 2026-12-07

### Dodane
- Ustawienia odpowiedzi zalecane przez autora modelu: odczyt z pliku GGUF (klucze
  `general.sampling.*`), z oznaczeniem przy polu; Twoje zmiany mają pierwszeństwo, przycisk
  „Przywróć zalecane” je usuwa.
- Nowe ustawienia ładowania: rozmiar paczki (batch), sposób wczytania pliku (mmap, mlock), warstwy MoE
  na procesorze, przesuwanie kontekstu po zapełnieniu, RoPE (częstotliwość bazowa i skala).
- Nowe ustawienia odpowiedzi: zakres kary za powtórzenia, XTC (prawdopodobieństwo i próg), teksty
  zatrzymania.
- Instrukcja systemowa jest zapamiętywana i wpisywana do każdej nowej rozmowy.

### Zmienione
- Ustawienia odpowiedzi są osobne dla każdego modelu. Zmienione wcześniej wspólne ustawienia
  odpowiedzi przechodzą do modeli, które miały zapisane ustawienia ładowania.
- Domyślna kara za powtórzenia: 1.1 zamiast 1.0 (wyłączonej), żeby model rzadziej się zapętlał.
- Instrukcja instalacji llama.cpp: gdzie są paczki dla Windows i że pliki `cudart` muszą leżeć obok
  `llama-server.exe`.

## [0.3.0] - 2026-12-07

### Dodane
- Aktualizacja dwuklikiem na `Aktualizuj.bat` dla aplikacji pobranej przez `git clone`: sprawdza,
  czy aplikacja jest zamknięta, pobiera nową wersję i pokazuje zmianę numeru wersji; rozmowy
  i ustawienia zostają bez zmian.

### Zmienione
- Instrukcja instalacji: pobieranie przez `git clone` zamiast ZIP; opis przejścia z wersji z ZIP.

## [0.2.0] - 2026-12-07

### Dodane
- Start dwuklikiem na `Uruchom LocalMost.pyw`, bez okna konsoli; ponowny dwuklik przy działającej
  aplikacji tylko otwiera ją w przeglądarce.
- Przycisk „Zamknij aplikację”: zwalnia model i kończy działanie programu.
- Dziennik aplikacji `logi/localmost.log`; błąd startu bez okna konsoli pokazuje się w okienku (Windows).

## [0.1.0] - 2026-12-07

### Dodane
- Rozmowa z modelem w przeglądarce z odpowiedzią wyświetlaną na bieżąco, przyciskami Zatrzymaj,
  Wygeneruj ponownie i Kopiuj oraz rozwijanym rozumowaniem modelu, jeśli model je podaje.
- Rozmowy zapisywane jako pliki JSON: lista, otwieranie, usuwanie; tytuł z pierwszej wiadomości.
- Wybór modelu GGUF z katalogu modeli (także z podkatalogami, jak w LM Studio).
- Ustawienia ładowania osobno dla każdego modelu: warstwy na karcie graficznej, długość kontekstu,
  wątki, flash attention, typ pamięci kontekstu.
- Ustawienia odpowiedzi: temperatura, maksymalna długość, Top K, Top P, Min P, kara za powtórzenia,
  seed; instrukcja systemowa w każdej rozmowie.
- Uruchamianie i zwalnianie `llama-server`, stan ładowania i przyczyna błędu z jego dziennika.
- Serwery tylko na 127.0.0.1, ochrona przed zapytaniami z innych stron, zakaz ładowania zasobów
  z zewnątrz.
