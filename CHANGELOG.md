# Historia zmian

Format: [Keep a Changelog](https://keepachangelog.com/pl/1.1.0/), numeracja:
[Semantic Versioning](https://semver.org/lang/pl/).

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
