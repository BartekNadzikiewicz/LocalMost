"use strict";

// The manual: a page of its own, built from the help entries of the settings (pomoc.js).
// The address after "#" is the id of a setting; the page opens scrolled to it.

const czytanie = document.getElementById("czytanie");
const naGore = document.getElementById("na-gore");

function element(nazwa, klasa, tekst) {
  const e = document.createElement(nazwa);
  if (klasa) e.className = klasa;
  if (tekst) e.textContent = tekst;
  return e;
}

function zbudujStrone() {
  const spis = document.getElementById("spis");
  const kartka = document.getElementById("kartka");
  for (const temat of POMOC) {
    const sekcja = element("section", "temat");
    sekcja.append(element("h2", "", temat.tytul), element("p", "wstep", temat.wstep));
    spis.append(element("h2", "", temat.tytul));
    for (const czesc of temat.czesci) {
      if (czesc.tytul) {
        sekcja.append(element("h3", "czesc", czesc.tytul));
        spis.append(element("h3", "", czesc.tytul));
      }
      for (const haslo of czesc.pola) {
        const wpis = element("article", "haslo");
        wpis.id = haslo.pole;
        const fakty = element("dl", "fakty");
        for (const [nazwa, wartosc] of haslo.fakty) fakty.append(element("dt", "", nazwa), element("dd", "", wartosc));
        wpis.append(element("h4", "", haslo.tytul), element("p", "skrot", haslo.krotko),
          element("p", "wyjasnienie", haslo.opis), fakty);
        sekcja.append(wpis);
        const odnosnik = element("a", "", haslo.tytul);
        odnosnik.href = "#" + haslo.pole;
        spis.append(odnosnik);
      }
    }
    kartka.append(sekcja);
  }
}

// Marks the setting named in the address and scrolls to it; without one the page starts at the top.
function pokazWskazane() {
  for (const e of document.querySelectorAll(".wskazane")) e.classList.remove("wskazane");
  for (const e of document.querySelectorAll('#spis [aria-current="true"]')) e.removeAttribute("aria-current");
  const pole = decodeURIComponent(location.hash.slice(1));
  const wpis = pole ? document.getElementById(pole) : null;
  if (!wpis || !wpis.classList.contains("haslo")) {
    czytanie.scrollTop = 0;
    return;
  }
  wpis.classList.add("wskazane");
  wpis.scrollIntoView();
  const odnosnik = document.querySelector(`#spis a[href="#${CSS.escape(pole)}"]`);
  odnosnik.setAttribute("aria-current", "true");
  odnosnik.scrollIntoView({ block: "nearest" });
}

// A tab opened from the application closes, and the browser goes back to the application's tab.
// A tab opened in another way (a bookmark, a typed address) cannot close itself, so it loads the application.
function wrocDoAplikacji() {
  if (window.opener && !window.opener.closed) window.close();
  else location.href = "/";
}

zbudujStrone();
pokazWskazane();
window.addEventListener("hashchange", pokazWskazane);
for (const przycisk of document.querySelectorAll(".wroc")) przycisk.addEventListener("click", wrocDoAplikacji);
czytanie.addEventListener("scroll", () => {
  naGore.hidden = czytanie.scrollTop < 400;
});
naGore.addEventListener("click", () => {
  czytanie.scrollTo({ top: 0, behavior: "smooth" });
});
