"use strict";

// Appearance of the application: theme, colour of the main buttons, text size and width of the conversation.
// It is kept in the browser's storage and applied before the page is drawn, so this file is loaded
// in <head> without "defer".
const Wyglad = (() => {
  const KLUCZ = "localmost-wyglad";
  const DOMYSLNY = Object.freeze({ motyw: "system", kolor: "neutralny", tekst: "sredni", szerokosc: "srednia" });
  const MOTYWY = ["system", "jasny", "ciemny"];
  // Ready-made colours, each in a variant for the light and for the dark theme.
  // "neutralny" is not on the list: it takes its colours from the theme.
  const KOLORY = Object.freeze({
    niebieski: { nazwa: "Niebieski", jasny: "#1d4ed8", ciemny: "#3b82f6" },
    turkusowy: { nazwa: "Turkusowy", jasny: "#0f766e", ciemny: "#14b8a6" },
    zielony: { nazwa: "Zielony", jasny: "#15803d", ciemny: "#22c55e" },
    pomaranczowy: { nazwa: "Pomarańczowy", jasny: "#c2410c", ciemny: "#f97316" },
    rozowy: { nazwa: "Różowy", jasny: "#be185d", ciemny: "#ec4899" },
    fioletowy: { nazwa: "Fioletowy", jasny: "#6d28d9", ciemny: "#8b5cf6" },
  });
  const SKALE_TEKSTU = { maly: 0.93, sredni: 1, duzy: 1.14 };
  const SZEROKOSCI = { waska: "640px", srednia: "768px", szeroka: "1040px" };
  const WLASNY_KOLOR = /^#[0-9a-f]{6}$/i;

  const korzen = document.documentElement;
  const systemCiemny = window.matchMedia("(prefers-color-scheme: dark)");
  const sluchacze = [];
  let wyglad = wczytaj();

  function poprawny(pole, wartosc) {
    if (pole === "motyw") return MOTYWY.includes(wartosc);
    if (pole === "kolor") return wartosc === "neutralny" || wartosc in KOLORY || WLASNY_KOLOR.test(wartosc);
    if (pole === "tekst") return wartosc in SKALE_TEKSTU;
    if (pole === "szerokosc") return wartosc in SZEROKOSCI;
    return false;
  }

  function wczytaj() {
    const wynik = { ...DOMYSLNY };
    let zapisany = null;
    try {
      zapisany = JSON.parse(localStorage.getItem(KLUCZ));
    } catch (e) {
      // storage unavailable or damaged: the default appearance stays
    }
    if (zapisany && typeof zapisany === "object") {
      for (const pole of Object.keys(DOMYSLNY)) {
        if (poprawny(pole, zapisany[pole])) wynik[pole] = zapisany[pole];
      }
    }
    return wynik;
  }

  function zapisz() {
    try {
      localStorage.setItem(KLUCZ, JSON.stringify(wyglad));
    } catch (e) {
      // without storage the appearance lasts until the page is closed
    }
  }

  function motyw() {
    if (wyglad.motyw !== "system") return wyglad.motyw;
    return systemCiemny.matches ? "ciemny" : "jasny";
  }

  // Colour of the main buttons in the current theme; null for the neutral one.
  function kolor() {
    if (wyglad.kolor === "neutralny") return null;
    return wyglad.kolor in KOLORY ? KOLORY[wyglad.kolor][motyw()] : wyglad.kolor;
  }

  // Relative luminance of a colour written as #rrggbb (WCAG 2).
  function jasnosc(barwa) {
    const [r, g, b] = [1, 3, 5].map((i) => {
      const v = parseInt(barwa.slice(i, i + 2), 16) / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  // Text on a button is black or white, whichever has the higher contrast with the button's colour.
  function napisNa(barwa) {
    const j = jasnosc(barwa);
    return (j + 0.05) / 0.05 > 1.05 / (j + 0.05) ? "#111111" : "#ffffff";
  }

  function zastosuj() {
    korzen.dataset.motyw = motyw();
    const barwa = kolor();
    if (barwa) {
      korzen.style.setProperty("--glowny", barwa);
      korzen.style.setProperty("--na-glownym", napisNa(barwa));
      korzen.style.setProperty("--pierscien", barwa + "55");
    } else {
      for (const zmienna of ["--glowny", "--na-glownym", "--pierscien"]) korzen.style.removeProperty(zmienna);
    }
    korzen.style.setProperty("--skala-tekstu", SKALE_TEKSTU[wyglad.tekst]);
    korzen.style.setProperty("--szerokosc-rozmowy", SZEROKOSCI[wyglad.szerokosc]);
    for (const sluchacz of sluchacze) sluchacz();
  }

  function ustaw(pole, wartosc) {
    if (!poprawny(pole, wartosc)) return;
    wyglad[pole] = wartosc;
    zapisz();
    zastosuj();
  }

  function przywroc() {
    wyglad = { ...DOMYSLNY };
    zapisz();
    zastosuj();
  }

  systemCiemny.addEventListener("change", zastosuj);
  // the appearance was changed in another tab of the application
  window.addEventListener("storage", (e) => {
    if (e.key !== KLUCZ) return;
    wyglad = wczytaj();
    zastosuj();
  });
  zastosuj();

  return {
    KOLORY,
    odczytaj: () => ({ ...wyglad }),
    motyw,
    ustaw,
    przywroc,
    // sluchacz is called after every change of the appearance
    poZmianie: (sluchacz) => sluchacze.push(sluchacz),
  };
})();
