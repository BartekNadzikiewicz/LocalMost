"use strict";

// Help for the settings. Every field of the settings panel has one entry here: "krotko" is the hint shown
// next to the field, "opis" and "fakty" are shown in the manual. "pole" is the id of the field in the panel.
const POMOC = [
  {
    id: "ladowanie",
    tytul: "Ładowanie modelu",
    wstep: "Te ustawienia decydują, jak model zostanie uruchomiony. Są zapamiętywane osobno dla każdego " +
      "modelu i zaczynają działać dopiero po kliknięciu Załaduj, bo model jest wtedy wczytywany od nowa.",
    czesci: [
      {
        tytul: "Podstawowe",
        pola: [
          {
            pole: "warstwy_gpu",
            tytul: "Warstwy na karcie graficznej",
            krotko: "Ile warstw modelu liczy karta graficzna.",
            opis: "Model składa się z warstw. Każda warstwa na karcie graficznej przyspiesza odpowiedzi " +
              "i zajmuje jej pamięć. „auto” dobiera liczbę do wolnej pamięci, „all” wymusza wszystkie, " +
              "a liczba ustawia dokładnie tyle warstw. Gdy na karcie jest tylko część warstw, resztę liczy " +
              "procesor i odpowiedzi są dużo wolniejsze.",
            fakty: [["Domyślnie", "auto"], ["Możliwe wartości", "auto, all albo liczba warstw"]],
          },
          {
            pole: "kontekst",
            tytul: "Długość kontekstu",
            krotko: "Ile tekstu model widzi naraz, w tokenach.",
            opis: "Kontekst to rozmowa razem z odpowiedzią, liczona w tokenach (kawałkach słów). Dłuższy " +
              "kontekst pozwala na dłuższe rozmowy, ale zajmuje więcej pamięci karty i może zepchnąć " +
              "warstwy modelu na procesor.",
            fakty: [["Domyślnie", "4096 tokenów"], ["Wartość 0", "długość zapisana w pliku modelu"]],
          },
          {
            pole: "watki",
            tytul: "Wątki procesora",
            krotko: "Ile wątków procesora liczy model.",
            opis: "Ma znaczenie, gdy część modelu liczy procesor.",
            fakty: [["Domyślnie", "-1, czyli automatycznie"]],
          },
          {
            pole: "flash_attention",
            tytul: "Flash attention",
            krotko: "Szybsze liczenie przy mniejszym zużyciu pamięci.",
            opis: "Sposób liczenia, który przyspiesza model i zmniejsza zużycie pamięci. „auto” włącza go " +
              "tam, gdzie jest obsługiwany.",
            fakty: [["Domyślnie", "auto"], ["Możliwe wartości", "auto, włączone, wyłączone"]],
          },
          {
            pole: "kv_cache_k",
            tytul: "Typ pamięci kontekstu K",
            krotko: "Dokładność zapisu pamięci rozmowy, część K.",
            opis: "Pamięć rozmowy (KV cache) ma dwie części: klucze (K) i wartości (V). Każdą można zapisać " +
              "w pełnej jakości (f16) albo oszczędniej (q8_0 i niżej). Oszczędniejszy zapis zajmuje mniej " +
              "pamięci kosztem jakości odpowiedzi.",
            fakty: [["Domyślnie", "f16"], ["Możliwe wartości", "lista w polu; typy zaczynające się od q są oszczędniejsze"]],
          },
          {
            pole: "kv_cache_v",
            tytul: "Typ pamięci kontekstu V",
            krotko: "Dokładność zapisu pamięci rozmowy, część V.",
            opis: "Druga część pamięci rozmowy, wartości (V). Zwykle ustawia się ją tak samo jak część K.",
            fakty: [["Domyślnie", "f16"], ["Możliwe wartości", "te same co dla części K"]],
          },
        ],
      },
      {
        tytul: "Więcej ustawień ładowania",
        pola: [
          {
            pole: "paczka",
            tytul: "Rozmiar paczki (batch)",
            krotko: "Ile tokenów model czyta w jednym kroku.",
            opis: "Mniejsza paczka zużywa mniej pamięci, ale wolniej czyta długie wiadomości.",
            fakty: [["Domyślnie", "2048 tokenów"]],
          },
          {
            pole: "wczytywanie",
            tytul: "Sposób wczytania pliku",
            krotko: "Jak plik modelu trafia do pamięci.",
            opis: "Mapowanie pliku (mmap) wczytuje z dysku tylko potrzebne części. Trzymanie w RAM (mlock) " +
              "sprawia, że system nie odkłada modelu na dysk. Można też wybrać zwykłe wczytanie całego " +
              "pliku, bez mapowania.",
            fakty: [
              ["Domyślnie", "automatycznie"],
              ["Możliwe wartości", "automatycznie, mapowanie pliku, zwykłe wczytanie, trzymanie w RAM, " +
                "mapowanie i trzymanie w RAM"],
            ],
          },
          {
            pole: "moe_na_procesorze",
            tytul: "Warstwy MoE na procesorze",
            krotko: "Dla modeli MoE: część wag zostaje w RAM.",
            opis: "Wagi ekspertów z tylu pierwszych warstw zostają w RAM i liczy je procesor, a reszta " +
              "modelu idzie na kartę graficzną. Pozwala to uruchomić model większy niż pamięć karty.",
            fakty: [
              ["Domyślnie", "0, czyli wyłączone"],
              ["Dla kogo", "tylko modele MoE (Mixture of Experts), np. z „A3B” w nazwie"],
            ],
          },
          {
            pole: "przesuwanie_kontekstu",
            tytul: "Przesuwanie kontekstu po zapełnieniu",
            krotko: "Po zapełnieniu kontekstu pomija początek rozmowy.",
            opis: "Włączone: gdy rozmowa zapełni cały kontekst, najstarsza część jest pomijana i model " +
              "pisze dalej. Wyłączone: odpowiedź kończy się razem z kontekstem.",
            fakty: [["Domyślnie", "wyłączone"]],
          },
          {
            pole: "limit_rozumowania",
            tytul: "Limit rozumowania (tokeny)",
            krotko: "Najwięcej tokenów na myślenie przed odpowiedzią.",
            opis: "Po wyczerpaniu limitu model musi przejść do odpowiedzi.",
            fakty: [
              ["Domyślnie", "-1, czyli bez limitu"],
              ["Wartość 0", "odpowiedź bez rozumowania"],
              ["Dla kogo", "tylko modele, które rozumują przed odpowiedzią"],
            ],
          },
          {
            pole: "kontekst_na_karcie",
            tytul: "Pamięć kontekstu na karcie graficznej",
            krotko: "Gdzie leży pamięć rozmowy: na karcie czy w RAM.",
            opis: "Włączone: pamięć rozmowy leży na karcie graficznej. Wyłączone: leży w RAM, więc długi " +
              "kontekst nie zabiera miejsca warstwom modelu, ale czytanie długich rozmów może być wolniejsze.",
            fakty: [["Domyślnie", "włączone"]],
          },
          {
            pole: "rope_baza",
            tytul: "RoPE: częstotliwość bazowa",
            krotko: "Dla zaawansowanych: wydłużanie kontekstu.",
            opis: "Zmienia sposób, w jaki model oznacza położenie słów w tekście. Służy do pracy z kontekstem " +
              "dłuższym niż ten, na którym model był uczony. Bez takiej potrzeby zostaw 0.",
            fakty: [["Domyślnie", "0, czyli wartość z pliku modelu"]],
          },
          {
            pole: "rope_skala",
            tytul: "RoPE: skala",
            krotko: "Dla zaawansowanych: wydłużanie kontekstu.",
            opis: "Drugie ustawienie do pracy z kontekstem dłuższym niż ten, na którym model był uczony. " +
              "Bez takiej potrzeby zostaw 0.",
            fakty: [["Domyślnie", "0, czyli wartość z pliku modelu"]],
          },
        ],
      },
    ],
  },
  {
    id: "odpowiedz",
    tytul: "Odpowiedź",
    wstep: "Te ustawienia decydują, jak model dobiera kolejne słowa. Są osobne dla każdego modelu, zapisują " +
      "się od razu i działają od następnej wiadomości. Pod nazwą pola napis „od autora” oznacza wartość " +
      "zalecaną w pliku modelu, a „zmienione” Twoją zmianę. Puste pole wraca do wartości zalecanej.",
    czesci: [
      {
        tytul: "Podstawowe",
        pola: [
          {
            pole: "rozumowanie",
            tytul: "Rozumowanie",
            krotko: "Jak długo model myśli przed odpowiedzią.",
            opis: "Niższy poziom to krótsze myślenie i szybsza odpowiedź, „wyłączone” to odpowiedź bez " +
              "myślenia. Lista poziomów pochodzi z pliku modelu.",
            fakty: [
              ["Domyślnie", "jak ustawia model"],
              ["Dla kogo", "tylko modele, które rozumują; dla pozostałych pola nie ma"],
            ],
          },
          {
            pole: "temperatura",
            tytul: "Temperatura",
            krotko: "Losowość odpowiedzi.",
            opis: "Niższa wartość daje odpowiedzi bardziej przewidywalne, wyższa bardziej różnorodne.",
            fakty: [["Domyślnie", "0,8 albo wartość od autora modelu"]],
          },
          {
            pole: "maks_dlugosc",
            tytul: "Maks. długość",
            krotko: "Najwięcej tokenów w jednej odpowiedzi.",
            opis: "Bez limitu model pisze, aż sam skończy albo skończy się kontekst.",
            fakty: [["Domyślnie", "-1, czyli bez limitu"]],
          },
          {
            pole: "top_k",
            tytul: "Top K",
            krotko: "Wybór tylko spośród K najbardziej prawdopodobnych słów.",
            opis: "Przy każdym słowie model wybiera tylko spośród tylu najbardziej prawdopodobnych możliwości.",
            fakty: [["Domyślnie", "40 albo wartość od autora modelu"], ["Wyłącza", "0"]],
          },
          {
            pole: "top_p",
            tytul: "Top P",
            krotko: "Wybór spośród słów o łącznym prawdopodobieństwie P.",
            opis: "Model bierze pod uwagę najbardziej prawdopodobne słowa, aż ich łączne prawdopodobieństwo " +
              "osiągnie tę wartość.",
            fakty: [["Domyślnie", "0,95 albo wartość od autora modelu"], ["Wyłącza", "1"]],
          },
          {
            pole: "min_p",
            tytul: "Min P",
            krotko: "Odrzuca słowa dużo mniej prawdopodobne niż najlepsze.",
            opis: "Odrzuca słowa, których prawdopodobieństwo jest mniejsze niż ta część prawdopodobieństwa " +
              "najlepszego słowa.",
            fakty: [["Domyślnie", "0,05 albo wartość od autora modelu"], ["Wyłącza", "0"]],
          },
          {
            pole: "seed",
            tytul: "Seed",
            krotko: "Ta sama wartość daje powtarzalne odpowiedzi.",
            opis: "Liczba, od której zaczyna się losowanie słów. Przy tej samej wartości, tych samych " +
              "ustawieniach i tej samej rozmowie model odpowie tak samo.",
            fakty: [["Domyślnie", "-1, czyli inna wartość przy każdej odpowiedzi"]],
          },
        ],
      },
      {
        tytul: "Kary za powtarzanie",
        pola: [
          {
            pole: "kara_powtorzen",
            tytul: "Kara za powtórzenia",
            krotko: "Zmniejsza powtarzanie niedawnych słów.",
            opis: "Wyższa wartość sprawia, że model rzadziej powtarza słowa z ostatniej części tekstu. " +
              "Wysokie wartości, np. 1,4, karzą też przecinki i częste słowa, co psuje tekst.",
            fakty: [
              ["Domyślnie", "1,1; gdy autor modelu podał własne zalecenia: 1"],
              ["Wyłącza", "1"],
            ],
          },
          {
            pole: "zakres_kary",
            tytul: "Zakres kary (tokeny)",
            krotko: "Ile ostatnich tokenów sprawdza kara za powtórzenia.",
            opis: "Przy małym zakresie kara nie widzi powtórzonej dłuższej linii ani akapitu.",
            fakty: [["Domyślnie", "64 tokeny"], ["Wartość -1", "cały kontekst"], ["Wyłącza", "0"]],
          },
          {
            pole: "kara_obecnosci",
            tytul: "Kara za obecność",
            krotko: "Obniża szansę każdego słowa, które już padło.",
            opis: "Działa tak samo mocno bez względu na to, ile razy słowo już padło. Część autorów modeli " +
              "zaleca ją przeciw zapętlaniu, np. 1,5. Wysoka wartość może mieszać języki.",
            fakty: [["Domyślnie", "0, czyli wyłączona"]],
          },
          {
            pole: "kara_czestosci",
            tytul: "Kara za częstość",
            krotko: "Im częściej słowo padło, tym mniejsza jego szansa.",
            opis: "Obniża szansę słowa tym mocniej, im częściej wystąpiło już w odpowiedzi.",
            fakty: [["Domyślnie", "0, czyli wyłączona"]],
          },
        ],
      },
      {
        tytul: "DRY: kara za powtarzanie fragmentów",
        pola: [
          {
            pole: "dry_mnoznik",
            tytul: "DRY: mnożnik",
            krotko: "Siła kary za powtarzanie całych fragmentów.",
            opis: "DRY karze powtarzanie całych fragmentów tekstu, które już padły, a nie pojedynczych słów. " +
              "Często stosowana wartość to 0,8.",
            fakty: [["Domyślnie", "0, czyli DRY wyłączone"]],
          },
          {
            pole: "dry_podstawa",
            tytul: "DRY: podstawa",
            krotko: "Jak szybko kara rośnie z długością powtórzenia.",
            opis: "Im wyższa wartość, tym mocniej karane są dłuższe powtórzone fragmenty.",
            fakty: [["Domyślnie", "1,75"]],
          },
          {
            pole: "dry_dlugosc",
            tytul: "DRY: dozwolona długość",
            krotko: "Powtórzenia do tej długości nie są karane.",
            opis: "Długość liczona w tokenach.",
            fakty: [["Domyślnie", "2 tokeny"]],
          },
          {
            pole: "dry_zakres",
            tytul: "DRY: zakres (tokeny)",
            krotko: "Ile ostatnich tokenów sprawdza DRY.",
            opis: "W tylu ostatnich tokenach DRY szuka fragmentów, które model zaczyna powtarzać.",
            fakty: [["Domyślnie", "64 tokeny"], ["Wartość -1", "cały kontekst"], ["Wyłącza", "0"]],
          },
        ],
      },
      {
        tytul: "Mirostat",
        pola: [
          {
            pole: "mirostat",
            tytul: "Mirostat",
            krotko: "Inny sposób losowania, o stałym poziomie zaskoczenia.",
            opis: "Mirostat sam pilnuje stałego poziomu zaskoczenia tekstu. Po włączeniu Top K, Top P i Min P " +
              "nie są używane.",
            fakty: [["Domyślnie", "wyłączony"], ["Możliwe wartości", "wyłączony, wersja 1, wersja 2"]],
          },
          {
            pole: "mirostat_tau",
            tytul: "Mirostat: tau",
            krotko: "Docelowy poziom zaskoczenia tekstu.",
            opis: "Niższa wartość daje tekst bardziej przewidywalny.",
            fakty: [["Domyślnie", "5"]],
          },
          {
            pole: "mirostat_eta",
            tytul: "Mirostat: eta",
            krotko: "Jak szybko Mirostat koryguje losowanie.",
            opis: "Wyższa wartość to szybsza reakcja na tekst zbyt przewidywalny albo zbyt zaskakujący.",
            fakty: [["Domyślnie", "0,1"]],
          },
        ],
      },
      {
        tytul: "Inne sposoby losowania",
        pola: [
          {
            pole: "typical_p",
            tytul: "Typical P",
            krotko: "Zostawia słowa o typowym prawdopodobieństwie.",
            opis: "Odrzuca słowa zarówno zbyt oczywiste, jak i zbyt mało prawdopodobne w danym miejscu.",
            fakty: [["Domyślnie", "1, czyli wyłączone"]],
          },
          {
            pole: "top_n_sigma",
            tytul: "Top N sigma",
            krotko: "Zostawia słowa bliskie najlepszemu.",
            opis: "Zostawia słowa odległe od najlepszego o najwyżej tyle odchyleń standardowych.",
            fakty: [["Domyślnie", "-1, czyli wyłączone"]],
          },
          {
            pole: "dynatemp_zakres",
            tytul: "Dynamiczna temperatura: zakres",
            krotko: "Temperatura zmienia się zależnie od pewności modelu.",
            opis: "Temperatura zmienia się w tym zakresie wokół ustawionej wartości: niższa, gdy model jest " +
              "pewny następnego słowa, wyższa, gdy waha się między wieloma.",
            fakty: [["Domyślnie", "0, czyli wyłączone"]],
          },
          {
            pole: "dynatemp_wykladnik",
            tytul: "Dynamiczna temperatura: wykładnik",
            krotko: "Kształt zależności temperatury od pewności modelu.",
            opis: "Działa tylko przy włączonej dynamicznej temperaturze.",
            fakty: [["Domyślnie", "1"]],
          },
          {
            pole: "xtc_prawdopodobienstwo",
            tytul: "XTC: prawdopodobieństwo",
            krotko: "Jak często odrzucane są najbardziej oczywiste słowa.",
            opis: "XTC (Exclude Top Choices) z takim prawdopodobieństwem odrzuca najbardziej oczywiste słowa, " +
              "żeby tekst był mniej schematyczny.",
            fakty: [["Domyślnie", "0, czyli wyłączone"]],
          },
          {
            pole: "xtc_prog",
            tytul: "XTC: próg",
            krotko: "Od jakiego prawdopodobieństwa słowo jest oczywiste.",
            opis: "XTC odrzuca tylko słowa o prawdopodobieństwie wyższym niż ten próg.",
            fakty: [["Domyślnie", "0,1"]],
          },
          {
            pole: "kolejnosc_samplerow",
            tytul: "Kolejność etapów losowania",
            krotko: "W jakiej kolejności działają sposoby losowania.",
            opis: "Nazwy etapów oddzielone średnikami. Etap pominięty na liście nie działa.",
            fakty: [
              ["Domyślnie", "puste pole, czyli kolejność llama-server"],
              ["Kolejność llama-server", "penalties;dry;top_n_sigma;top_k;typ_p;top_p;min_p;xtc;temperature"],
            ],
          },
        ],
      },
      {
        tytul: "Zatrzymanie",
        pola: [
          {
            pole: "teksty_stopu",
            tytul: "Teksty zatrzymania",
            krotko: "Gdy model napisze taki tekst, odpowiedź się kończy.",
            opis: "Jeden tekst w linii.",
            fakty: [["Domyślnie", "brak"]],
          },
        ],
      },
    ],
  },
  {
    id: "instrukcja-systemowa",
    tytul: "Instrukcja systemowa",
    wstep: "Stałe polecenie, które model dostaje przed rozmową, na przykład w jakim języku i jak obszernie " +
      "ma odpowiadać.",
    czesci: [
      {
        tytul: "",
        pola: [
          {
            pole: "instrukcja",
            tytul: "Instrukcja systemowa",
            krotko: "Stałe polecenie dla modelu w tej rozmowie.",
            opis: "Jest zapisywana w bieżącej rozmowie i wpisywana do każdej nowej rozmowy.",
            fakty: [["Domyślnie", "pusta"]],
          },
        ],
      },
    ],
  },
  {
    id: "wyglad",
    tytul: "Wygląd aplikacji",
    wstep: "Te ustawienia zmieniają tylko wygląd. Dotyczą całej aplikacji, a nie wybranego modelu, działają " +
      "od razu i są zapamiętywane w tej przeglądarce.",
    czesci: [
      {
        tytul: "",
        pola: [
          {
            pole: "wyglad-motyw",
            tytul: "Motyw",
            krotko: "Jasne albo ciemne tło aplikacji.",
            opis: "„Jak system” bierze ustawienie z systemu i zmienia się razem z nim, na przykład wieczorem " +
              "na ciemny.",
            fakty: [["Domyślnie", "jak system"], ["Możliwe wartości", "jak system, jasny, ciemny"]],
          },
          {
            pole: "wyglad-kolor",
            tytul: "Kolor przycisków",
            krotko: "Kolor głównych przycisków i przełączników.",
            opis: "Dotyczy przycisku wysyłania, przycisku Załaduj, włączonych przełączników i obwódki " +
              "zaznaczonego pola. Ostatnie, kolorowe kółko otwiera okno wyboru dowolnego koloru. Kolor " +
              "napisu na przycisku dobiera się sam, tak żeby był czytelny.",
            fakty: [
              ["Domyślnie", "neutralny: czarny w jasnym motywie, biały w ciemnym"],
              ["Możliwe wartości", "neutralny, sześć gotowych kolorów albo własny"],
            ],
          },
          {
            pole: "wyglad-tekst",
            tytul: "Rozmiar tekstu rozmowy",
            krotko: "Wielkość liter w rozmowie.",
            opis: "Zmienia tekst wiadomości, odpowiedzi, kodu i pola pisania. Lista rozmów i ustawienia " +
              "zostają bez zmian.",
            fakty: [["Domyślnie", "średni"], ["Możliwe wartości", "mały, średni, duży"]],
          },
          {
            pole: "wyglad-szerokosc",
            tytul: "Szerokość rozmowy",
            krotko: "Jak szeroka jest kolumna z rozmową.",
            opis: "Węższa kolumna ułatwia czytanie długiego tekstu. Szersza mieści dłuższe linie kodu " +
              "i szersze tabele bez przewijania w bok.",
            fakty: [["Domyślnie", "średnia"], ["Możliwe wartości", "wąska, średnia, szeroka"]],
          },
        ],
      },
    ],
  },
];
