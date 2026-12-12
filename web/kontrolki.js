"use strict";

// Controls shared by the pages of the application: icons, drop-down menus, lists of choices drawn by the
// page instead of the system, the hint shown next to a setting and the edge that resizes a side panel.
const Kontrolki = (() => {
  const SVG = "http://www.w3.org/2000/svg";

  // An icon from the set defined at the top of the page (<symbol id="i-...">).
  function ikona(nazwa) {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("class", "i");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS(SVG, "use");
    use.setAttribute("href", "#i-" + nazwa);
    svg.append(use);
    return svg;
  }

  // ---------- drop-down menu ----------

  let otwarte = null; // {menu, przycisk, poZamknieciu}

  function zamknijMenu() {
    if (!otwarte) return;
    const { menu, przycisk, poZamknieciu } = otwarte;
    otwarte = null;
    przycisk.setAttribute("aria-expanded", "false");
    poZamknieciu(menu);
  }

  // Shows the menu under the button (above it when there is no room below), at least as wide as the button.
  // poZamknieciu(menu) is called when the menu closes: by a choice, Escape, a click elsewhere or scrolling.
  function pokazMenu(menu, przycisk, poZamknieciu) {
    zamknijMenu();
    otwarte = { menu, przycisk, poZamknieciu };
    przycisk.setAttribute("aria-expanded", "true");
    menu.hidden = false;
    const r = przycisk.getBoundingClientRect();
    menu.style.minWidth = r.width + "px";
    const odstep = 4;
    const margines = 8;
    const podPrzyciskiem = window.innerHeight - r.bottom - odstep - margines;
    const nadPrzyciskiem = r.top - odstep - margines;
    const wGore = menu.offsetHeight > podPrzyciskiem && nadPrzyciskiem > podPrzyciskiem;
    menu.style.maxHeight = Math.max(120, wGore ? nadPrzyciskiem : podPrzyciskiem) + "px";
    menu.style.top = (wGore ? r.top - odstep - menu.offsetHeight : r.bottom + odstep) + "px";
    menu.style.left = Math.max(margines, Math.min(r.left, window.innerWidth - menu.offsetWidth - margines)) + "px";
  }

  document.addEventListener("pointerdown", (e) => {
    if (otwarte && !otwarte.menu.contains(e.target) && !otwarte.przycisk.contains(e.target)) zamknijMenu();
  });
  document.addEventListener("keydown", (e) => {
    if (!otwarte) return;
    if (e.key === "Escape") {
      const { przycisk } = otwarte;
      zamknijMenu();
      przycisk.focus();
      return;
    }
    const kroki = { ArrowDown: 1, ArrowUp: -1 };
    if (!(e.key in kroki) && e.key !== "Home" && e.key !== "End") return;
    // in a text field of the menu only the down arrow leaves the field; the other keys move the cursor
    if (e.target.matches("input") && e.key !== "ArrowDown") return;
    const opcje = [...otwarte.menu.querySelectorAll(".opcja")];
    if (!opcje.length) return;
    e.preventDefault();
    const biezaca = opcje.indexOf(document.activeElement);
    let nastepna;
    if (e.key === "Home") nastepna = 0;
    else if (e.key === "End") nastepna = opcje.length - 1;
    else nastepna = Math.max(0, Math.min(opcje.length - 1, biezaca + kroki[e.key]));
    opcje[nastepna].focus();
  });
  // A menu has a fixed position, so it would stay behind when the panel under it scrolls.
  document.addEventListener("scroll", (e) => {
    if (otwarte && !otwarte.menu.contains(e.target)) zamknijMenu();
  }, true);
  window.addEventListener("resize", zamknijMenu);

  // ---------- list of choices ----------

  const listy = new Map(); // <select> -> function refreshing the caption of its button

  // Replaces the system list of a <select> with a button and a menu drawn by the page. The <select> stays
  // in the document as the place where the value lives; a choice in the menu sends its "change" event.
  function listaWyboru(select) {
    const przycisk = document.createElement("button");
    przycisk.type = "button";
    przycisk.className = "wybor";
    przycisk.id = select.id + "-wybor";
    przycisk.setAttribute("aria-haspopup", "listbox");
    przycisk.setAttribute("aria-expanded", "false");
    const napis = document.createElement("span");
    przycisk.append(napis, ikona("dol"));
    const etykieta = document.querySelector(`label[for="${select.id}"]`);
    if (etykieta) etykieta.htmlFor = przycisk.id;
    select.hidden = true;
    select.after(przycisk);

    const odswiez = () => {
      const wybrana = select.selectedOptions[0];
      napis.textContent = wybrana ? wybrana.textContent : "";
    };
    listy.set(select, odswiez);
    odswiez();

    przycisk.addEventListener("click", () => {
      if (otwarte && otwarte.przycisk === przycisk) {
        zamknijMenu();
        return;
      }
      const menu = document.createElement("div");
      menu.className = "menu";
      menu.setAttribute("role", "listbox");
      for (const opcja of select.options) {
        const pozycja = document.createElement("button");
        pozycja.type = "button";
        pozycja.className = "opcja";
        pozycja.setAttribute("role", "option");
        pozycja.setAttribute("aria-selected", String(opcja.selected));
        const tekst = document.createElement("span");
        tekst.textContent = opcja.textContent;
        pozycja.append(tekst, ikona("haczyk"));
        pozycja.addEventListener("click", () => {
          zamknijMenu();
          przycisk.focus();
          if (select.value === opcja.value) return;
          select.value = opcja.value;
          odswiez();
          select.dispatchEvent(new Event("change", { bubbles: true }));
        });
        menu.append(pozycja);
      }
      document.body.append(menu);
      pokazMenu(menu, przycisk, () => menu.remove());
      (menu.querySelector('[aria-selected="true"]') || menu.firstElementChild).focus();
    });
  }

  // To be called after the page itself changes the value or the options of a <select>.
  function odswiezListy() {
    for (const odswiez of listy.values()) odswiez();
  }

  // ---------- hint ----------

  let dymek = null;

  function ukryjDymek() {
    if (dymek) dymek.hidden = true;
  }

  // Shows a short text above the element (below it at the top edge of the window).
  function pokazDymek(element, tekst) {
    if (!dymek) {
      dymek = document.createElement("div");
      dymek.className = "dymek";
      dymek.setAttribute("role", "tooltip");
      document.body.append(dymek);
    }
    dymek.textContent = tekst;
    dymek.hidden = false;
    const r = element.getBoundingClientRect();
    const margines = 8;
    const lewo = r.left + r.width / 2 - dymek.offsetWidth / 2;
    const gora = r.top - dymek.offsetHeight - margines;
    dymek.style.left = Math.max(margines, Math.min(lewo, window.innerWidth - dymek.offsetWidth - margines)) + "px";
    dymek.style.top = (gora < margines ? r.bottom + margines : gora) + "px";
  }

  // ---------- width of a side panel ----------

  // uchwyt: the edge of the panel that is dragged. The width goes to the CSS variable `zmienna` of the
  // page; `kierunek` is 1 when dragging to the right widens the panel and -1 when it narrows it.
  // poZmianie(width) is called when the drag ends; width is null after a double click (default width).
  function zmianaSzerokosci(uchwyt, { zmienna, min, max, kierunek, poZmianie }) {
    const korzen = document.documentElement;
    const panel = uchwyt.parentElement;
    const ustaw = (szerokosc) => {
      const w = Math.round(Math.max(min, Math.min(max, szerokosc)));
      korzen.style.setProperty(zmienna, w + "px");
      return w;
    };

    uchwyt.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      const poczatek = e.clientX;
      const szerokosc = panel.getBoundingClientRect().width;
      let nowa = szerokosc;
      uchwyt.setPointerCapture(e.pointerId);
      korzen.classList.add("zmiana-szerokosci");
      const ruch = (r) => {
        nowa = ustaw(szerokosc + kierunek * (r.clientX - poczatek));
      };
      const koniec = () => {
        uchwyt.removeEventListener("pointermove", ruch);
        uchwyt.removeEventListener("pointerup", koniec);
        uchwyt.removeEventListener("pointercancel", koniec);
        korzen.classList.remove("zmiana-szerokosci");
        if (nowa !== szerokosc) poZmianie(nowa);
      };
      uchwyt.addEventListener("pointermove", ruch);
      uchwyt.addEventListener("pointerup", koniec);
      uchwyt.addEventListener("pointercancel", koniec);
    });
    uchwyt.addEventListener("dblclick", () => {
      korzen.style.removeProperty(zmienna);
      poZmianie(null);
    });
    uchwyt.addEventListener("keydown", (e) => {
      const kroki = { ArrowRight: 16, ArrowLeft: -16 };
      if (!(e.key in kroki)) return;
      e.preventDefault();
      poZmianie(ustaw(panel.getBoundingClientRect().width + kierunek * kroki[e.key]));
    });
  }

  return { ikona, pokazMenu, zamknijMenu, listaWyboru, odswiezListy, pokazDymek, ukryjDymek, zmianaSzerokosci };
})();
