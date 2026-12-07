# Historia zmian

Format: [Keep a Changelog](https://keepachangelog.com/pl/1.1.0/), numeracja:
[Semantic Versioning](https://semver.org/lang/pl/).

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
