"use strict";

// Formatting of model responses written in Markdown: text -> tree -> page elements.
// The model's text reaches the page only as text nodes (never through innerHTML), so
// HTML tags in a response are shown as plain text. Images are not loaded.

(function (globalny) {
  const LITERA = /[\p{L}\p{N}]/u;
  const ZNAKI_UCIECZKI = "\\`*_{}[]()<>#+-.!|~\"'$%&,/:;=?@^";
  const MAKS_ZASIEG = 5000;      // how far to look for the end of a link or a formula
  const MAKS_ZAGNIEZDZENIE = 12;

  // ---------- helpers ----------

  function wciecie(linia) {
    let n = 0;
    for (const z of linia) {
      if (z === " ") n += 1;
      else if (z === "\t") n += 4 - (n % 4);
      else break;
    }
    return n;
  }

  // removes at most n columns of whitespace from the start of a line
  function bezWciecia(linia, n) {
    let kolumna = 0;
    let i = 0;
    while (i < linia.length && kolumna < n) {
      if (linia[i] === " ") kolumna += 1;
      else if (linia[i] === "\t") kolumna += 4 - (kolumna % 4);
      else break;
      i += 1;
    }
    return " ".repeat(Math.max(0, kolumna - n)) + linia.slice(i);
  }

  const pusta = (linia) => linia.trim() === "";

  const WZOR_PLOTU = /^ {0,3}(`{3,}|~{3,})(.*)$/;
  const WZOR_NAGLOWKA = /^ {0,3}(#{1,6})(?:[ \t]+(.*))?$/;
  const WZOR_LINII = /^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$/;
  const WZOR_CYTATU = /^ {0,3}>/;
  const WZOR_PUNKTU = /^([ \t]*)([-*+]|\d{1,9}[.)])(?:([ \t]+)(.*))?$/;
  const WZOR_SEPARATORA = /^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$/;

  function plot(linia) {
    const m = WZOR_PLOTU.exec(linia);
    if (!m) return null;
    if (m[1][0] === "`" && m[2].includes("`")) return null;
    return { znak: m[1][0], dlugosc: m[1].length, opis: m[2].trim(), wciecie: wciecie(linia) };
  }

  function punkt(linia) {
    if (WZOR_LINII.test(linia)) return null;
    const m = WZOR_PUNKTU.exec(linia);
    if (!m) return null;
    const numerowany = /\d/.test(m[2][0]);
    const odstep = m[3] === undefined ? 1 : wciecie(m[3]) > 4 ? 1 : wciecie(m[3]);
    return {
      wciecie: wciecie(m[1]),
      numerowany,
      numer: numerowany ? parseInt(m[2], 10) : null,
      tresc: m[4] === undefined ? "" : m[4],
      wciecieTresci: wciecie(m[1]) + m[2].length + odstep,
    };
  }

  function komorki(linia) {
    let s = linia.trim();
    if (s.startsWith("|")) s = s.slice(1);
    if (s.endsWith("|") && !s.endsWith("\\|")) s = s.slice(0, -1);
    const wynik = [];
    let biezaca = "";
    let wKodzie = false;
    for (let i = 0; i < s.length; i += 1) {
      if (s[i] === "\\" && s[i + 1] === "|") { biezaca += "|"; i += 1; continue; }
      if (s[i] === "`") wKodzie = !wKodzie;
      if (s[i] === "|" && !wKodzie) { wynik.push(biezaca.trim()); biezaca = ""; continue; }
      biezaca += s[i];
    }
    wynik.push(biezaca.trim());
    return wynik;
  }

  function poczatekTabeli(linie, i) {
    if (i + 1 >= linie.length || !linie[i].includes("|")) return false;
    const separator = linie[i + 1];
    if (!separator.includes("-") || !WZOR_SEPARATORA.test(separator)) return false;
    if (!separator.includes("|") && komorki(linie[i]).length !== 1) return false;
    return komorki(linie[i]).length === komorki(separator).length;
  }

  // whether the line starts a block that interrupts a paragraph
  function przerywaAkapit(linie, i) {
    const linia = linie[i];
    if (plot(linia) || WZOR_NAGLOWKA.test(linia) || WZOR_LINII.test(linia) || WZOR_CYTATU.test(linia)) return true;
    const p = punkt(linia);
    if (p && p.tresc !== "" && (!p.numerowany || p.numer === 1)) return true;
    return poczatekTabeli(linie, i);
  }

  // ---------- blocks ----------

  function bloki(linie, glebokosc) {
    const wynik = [];
    if (glebokosc > MAKS_ZAGNIEZDZENIE) {
      wynik.push({ t: "akapit", d: wLinii(linie.join("\n")) });
      return wynik;
    }
    let i = 0;
    while (i < linie.length) {
      const linia = linie[i];
      if (pusta(linia)) { i += 1; continue; }

      const p = plot(linia);
      if (p) {
        const tresc = [];
        let zamkniety = false;
        i += 1;
        while (i < linie.length) {
          const koniec = new RegExp("^ {0,3}\\" + p.znak + "{" + p.dlugosc + ",}[ \\t]*$");
          if (koniec.test(linie[i])) { zamkniety = true; i += 1; break; }
          tresc.push(bezWciecia(linie[i], p.wciecie));
          i += 1;
        }
        wynik.push({ t: "kod", jezyk: p.opis.split(/\s+/)[0] || "", tekst: tresc.join("\n"), zamkniety });
        continue;
      }

      const n = WZOR_NAGLOWKA.exec(linia);
      if (n) {
        const tekst = (n[2] || "").replace(/[ \t]+#+[ \t]*$/, "").replace(/^#+[ \t]*$/, "").trim();
        wynik.push({ t: "naglowek", poziom: n[1].length, d: wLinii(tekst) });
        i += 1;
        continue;
      }

      if (WZOR_LINII.test(linia)) {
        wynik.push({ t: "linia" });
        i += 1;
        continue;
      }

      if (WZOR_CYTATU.test(linia)) {
        const tresc = [];
        while (i < linie.length && WZOR_CYTATU.test(linie[i])) {
          tresc.push(linie[i].replace(/^ {0,3}> ?/, ""));
          i += 1;
        }
        wynik.push({ t: "cytat", bloki: bloki(tresc, glebokosc + 1) });
        continue;
      }

      if (punkt(linia)) {
        const [lista, nastepna] = czytajListe(linie, i, glebokosc);
        wynik.push(lista);
        i = nastepna;
        continue;
      }

      if (poczatekTabeli(linie, i)) {
        const naglowki = komorki(linia);
        const wyrownanie = komorki(linie[i + 1]).map((k) =>
          k.startsWith(":") && k.endsWith(":") ? "center" : k.endsWith(":") ? "right" : k.startsWith(":") ? "left" : "");
        const wiersze = [];
        i += 2;
        while (i < linie.length && !pusta(linie[i]) && linie[i].includes("|")) {
          const k = komorki(linie[i]).slice(0, naglowki.length);
          while (k.length < naglowki.length) k.push("");
          wiersze.push(k.map(wLinii));
          i += 1;
        }
        wynik.push({ t: "tabela", naglowki: naglowki.map(wLinii), wyrownanie, wiersze });
        continue;
      }

      const akapit = [linia.trim()];
      i += 1;
      while (i < linie.length && !pusta(linie[i]) && !przerywaAkapit(linie, i)) {
        akapit.push(linie[i].trim());
        i += 1;
      }
      wynik.push({ t: "akapit", d: wLinii(akapit.join("\n")) });
    }
    return wynik;
  }

  function czytajListe(linie, start, glebokosc) {
    const pierwszy = punkt(linie[start]);
    const lista = { t: "lista", numerowana: pierwszy.numerowany, start: pierwszy.numer, luzna: false, pozycje: [] };
    let i = start;
    while (i < linie.length) {
      const p = punkt(linie[i]);
      if (!p || p.numerowany !== lista.numerowana || p.wciecie > pierwszy.wciecie + 1 || p.wciecie < pierwszy.wciecie) break;
      const tresc = [p.tresc];
      let poPustej = false;
      i += 1;
      while (i < linie.length) {
        const linia = linie[i];
        if (pusta(linia)) {
          let j = i + 1;
          while (j < linie.length && pusta(linie[j])) j += 1;
          if (j >= linie.length) { i = j; break; }
          const dalej = punkt(linie[j]);
          if (wciecie(linie[j]) >= p.wciecieTresci || (dalej && dalej.wciecie > pierwszy.wciecie + 1)) {
            for (; i < j; i += 1) tresc.push("");
            poPustej = true;
            lista.luzna = true;
            continue;
          }
          if (dalej && dalej.numerowany === lista.numerowana && dalej.wciecie >= pierwszy.wciecie
              && dalej.wciecie <= pierwszy.wciecie + 1) {
            lista.luzna = true;
            i = j;
          }
          break;
        }
        const nast = punkt(linia);
        const w = wciecie(linia);
        if (nast && nast.wciecie <= pierwszy.wciecie + 1) break;           // next item of this list or of a list above
        if (w >= p.wciecieTresci || nast) {                                 // item content or a nested list
          tresc.push(bezWciecia(linia, Math.min(w, p.wciecieTresci)));
          i += 1;
          continue;
        }
        if (poPustej || przerywaAkapit(linie, i)) break;
        tresc.push(linia.trim());                                           // paragraph continuation without indentation
        i += 1;
      }
      const pozycja = { bloki: null };
      const pole = /^\[([ xX])\][ \t]+/.exec(tresc[0]);
      if (pole) {
        pozycja.pole = pole[1] !== " ";
        tresc[0] = tresc[0].slice(pole[0].length);
      }
      pozycja.bloki = bloki(tresc, glebokosc + 1);
      lista.pozycje.push(pozycja);
    }
    return [lista, i];
  }

  // ---------- inline text ----------

  function bezpiecznyAdres(adres) {
    return /^(https?:\/\/|mailto:)[^\s]+$/i.test(adres);
  }

  // end of the code span starting at s[i] (a run of ` characters); -1 when it is not closed
  function koniecKodu(s, i) {
    let n = 0;
    while (s[i + n] === "`") n += 1;
    let j = i + n;
    while (j < s.length) {
      if (s[j] !== "`") { j += 1; continue; }
      let m = 0;
      while (s[j + m] === "`") m += 1;
      if (m === n) return { poczatek: i + n, koniec: j, za: j + n, dlugosc: n };
      j += m;
    }
    return { dlugosc: n, za: -1 };
  }

  function czytajLink(s, i) {
    // s[i] === "["
    let glebokosc = 0;
    let j = i;
    const granica = Math.min(s.length, i + MAKS_ZASIEG);
    for (; j < granica; j += 1) {
      if (s[j] === "\\") { j += 1; continue; }
      if (s[j] === "`") {
        const k = koniecKodu(s, j);
        j = (k.za === -1 ? j + k.dlugosc : k.za) - 1;
        continue;
      }
      if (s[j] === "[") glebokosc += 1;
      else if (s[j] === "]") { glebokosc -= 1; if (glebokosc === 0) break; }
    }
    if (j >= granica || s[j + 1] !== "(") return null;
    const napis = s.slice(i + 1, j);
    let k = j + 2;
    while (s[k] === " " || s[k] === "\n") k += 1;
    let adres = "";
    if (s[k] === "<") {
      const koniec = s.indexOf(">", k);
      if (koniec === -1) return null;
      adres = s.slice(k + 1, koniec);
      k = koniec + 1;
    } else {
      let nawiasy = 0;
      const od = k;
      for (; k < s.length; k += 1) {
        if (s[k] === "\\") { k += 1; continue; }
        if (/\s/.test(s[k])) break;
        if (s[k] === "(") nawiasy += 1;
        else if (s[k] === ")") { if (nawiasy === 0) break; nawiasy -= 1; }
      }
      adres = s.slice(od, k);
    }
    while (s[k] === " " || s[k] === "\n") k += 1;
    if (s[k] === '"' || s[k] === "'") {
      const koniec = s.indexOf(s[k], k + 1);
      if (koniec === -1) return null;
      k = koniec + 1;
      while (s[k] === " " || s[k] === "\n") k += 1;
    }
    if (s[k] !== ")") return null;
    return { napis, adres: adres.trim(), za: k + 1 };
  }

  // looks for the end of emphasis made of the character `znak` with length `ile`, starting from s[od]
  function zamkniecie(s, od, znak, ile) {
    let j = od;
    while (j < s.length) {
      if (s[j] === "\\") { j += 2; continue; }
      if (s[j] === "`") {
        const k = koniecKodu(s, j);
        j = k.za === -1 ? j + k.dlugosc : k.za;
        continue;
      }
      if (s[j] !== znak) { j += 1; continue; }
      let ciag = 0;
      while (s[j + ciag] === znak) ciag += 1;
      const pasuje = ciag >= ile && !(ile === 1 && ciag === 2);
      if (pasuje && j > od && !/\s/.test(s[j - 1])) {
        const miejsce = j + ciag - ile;
        const zaNim = s[j + ciag];
        if (znak !== "_" || zaNim === undefined || !LITERA.test(zaNim)) return miejsce;
      }
      j += ciag;
    }
    return -1;
  }

  function wLinii(s, glebokosc) {
    const poziom = glebokosc || 0;
    const wynik = [];
    let bufor = "";
    const wypchnij = () => {
      if (bufor) { wynik.push({ t: "tekst", w: bufor }); bufor = ""; }
    };
    if (poziom > MAKS_ZAGNIEZDZENIE) return s ? [{ t: "tekst", w: s }] : [];
    const bezZamkniecia = new Set();  // character and length for which there is no closing until the end of the text
    let i = 0;
    while (i < s.length) {
      const z = s[i];

      // math formulas (LaTeX) stay unchanged, so that * and _ characters inside them are not formatting
      const ogranicznik = z === "\\" && (s[i + 1] === "(" || s[i + 1] === "[") ? (s[i + 1] === "(" ? "\\)" : "\\]")
        : z === "$" && s[i + 1] === "$" ? "$$" : null;
      if (ogranicznik) {
        const koniec = s.indexOf(ogranicznik, i + 2);
        if (koniec !== -1 && koniec - i <= MAKS_ZASIEG) {
          wypchnij();
          wynik.push({ t: "wzor", w: s.slice(i, koniec + 2) });
          i = koniec + 2;
          continue;
        }
      }
      if (z === "\\" && i + 1 < s.length && ZNAKI_UCIECZKI.includes(s[i + 1])) {
        bufor += s[i + 1];
        i += 2;
        continue;
      }
      if (z === "\n") {
        bufor = bufor.replace(/[ \t]+$/, "");
        wypchnij();
        wynik.push({ t: "br" });
        i += 1;
        continue;
      }
      if (z === "`") {
        const k = koniecKodu(s, i);
        if (k.za === -1) { bufor += "`".repeat(k.dlugosc); i += k.dlugosc; continue; }
        let kod = s.slice(k.poczatek, k.koniec).replace(/\n/g, " ");
        if (kod.length > 2 && kod.startsWith(" ") && kod.endsWith(" ") && kod.trim() !== "") kod = kod.slice(1, -1);
        wypchnij();
        wynik.push({ t: "kodwl", w: kod });
        i = k.za;
        continue;
      }
      if (z === "[" || (z === "!" && s[i + 1] === "[")) {
        const obraz = z === "!";
        const link = czytajLink(s, obraz ? i + 1 : i);
        if (link && bezpiecznyAdres(link.adres)) {
          wypchnij();
          const napis = link.napis.trim() || link.adres;
          wynik.push({ t: "link", adres: link.adres, obraz, d: obraz ? [{ t: "tekst", w: napis }] : wLinii(napis, poziom + 1) });
          i = link.za;
          continue;
        }
      }
      if (z === "<") {
        const m = /^<((?:https?:\/\/|mailto:)[^\s<>]+)>/i.exec(s.slice(i, i + 2100));
        if (m) {
          wypchnij();
          wynik.push({ t: "link", adres: m[1], d: [{ t: "tekst", w: m[1] }] });
          i += m[0].length;
          continue;
        }
      }
      if (z === "h" && (i === 0 || !LITERA.test(s[i - 1]))) {
        const m = /^https?:\/\/[^\s<>`]+/i.exec(s.slice(i, i + 2100));
        if (m) {
          let adres = m[0];
          for (;;) {
            const ostatni = adres[adres.length - 1];
            if (".,;:!?*_~'\"".includes(ostatni)) adres = adres.slice(0, -1);
            else if (ostatni === ")" && adres.split("(").length <= adres.split(")").length - 1) adres = adres.slice(0, -1);
            else break;
          }
          if (adres.length > "https://".length) {
            wypchnij();
            wynik.push({ t: "link", adres, d: [{ t: "tekst", w: adres }] });
            i += adres.length;
            continue;
          }
        }
      }
      if (z === "*" || z === "_" || z === "~") {
        let ciag = 0;
        while (s[i + ciag] === z) ciag += 1;
        const przed = i > 0 ? s[i - 1] : undefined;
        const za = s[i + ciag];
        let zrobione = false;
        const mozeOtwierac = za !== undefined && !/\s/.test(za) && (z !== "_" || przed === undefined || !LITERA.test(przed));
        if (mozeOtwierac) {
          const dlugosci = z === "~" ? (ciag >= 2 ? [2] : []) : [3, 2, 1].filter((d) => d <= ciag);
          for (const ile of dlugosci) {
            const od = i + ciag;
            if (bezZamkniecia.has(z + ile)) continue;
            const koniec = zamkniecie(s, od, z, ile);
            if (koniec === -1) bezZamkniecia.add(z + ile);
            if (koniec === -1 || koniec === od) continue;
            const srodek = wLinii(s.slice(od, koniec), poziom + 1);
            bufor += z.repeat(ciag - ile);
            wypchnij();
            if (z === "~") wynik.push({ t: "s", d: srodek });
            else if (ile === 3) wynik.push({ t: "b", d: [{ t: "i", d: srodek }] });
            else wynik.push({ t: ile === 2 ? "b" : "i", d: srodek });
            i = koniec + ile;
            zrobione = true;
            break;
          }
        }
        if (!zrobione) { bufor += z.repeat(ciag); i += ciag; }
        continue;
      }
      bufor += z;
      i += 1;
    }
    wypchnij();
    return wynik;
  }

  function drzewo(tekst) {
    return bloki(String(tekst).replace(/\r\n?/g, "\n").split("\n"), 0);
  }

  // ---------- page elements ----------

  // dodatkiKodu(block, header, frame): called for every finished code block, so that the page can add its own buttons
  function elementy(tekst, dokument, dodatkiKodu) {
    const dok = dokument || globalny.document;
    const nowy = (nazwa, klasa) => {
      const e = dok.createElement(nazwa);
      if (klasa) e.className = klasa;
      return e;
    };

    function linia(wezly, rodzic) {
      for (const w of wezly) {
        if (w.t === "tekst") rodzic.append(dok.createTextNode(w.w));
        else if (w.t === "br") rodzic.append(nowy("br"));
        else if (w.t === "kodwl") { const e = nowy("code"); e.textContent = w.w; rodzic.append(e); }
        else if (w.t === "wzor") { const e = nowy("span", "wzor"); e.textContent = w.w; rodzic.append(e); }
        else if (w.t === "link") {
          const e = nowy("a");
          e.href = w.adres;
          e.title = w.adres;
          e.target = "_blank";
          e.rel = "noopener noreferrer";
          if (w.obraz) e.append(dok.createTextNode("obraz: "));
          linia(w.d, e);
          rodzic.append(e);
        } else {
          const e = nowy({ b: "strong", i: "em", s: "del" }[w.t]);
          linia(w.d, e);
          rodzic.append(e);
        }
      }
    }

    function blokKodu(w) {
      const ramka = nowy("div", "blok-kodu");
      const naglowek = nowy("div", "naglowek-kodu");
      const jezyk = nowy("span");
      jezyk.textContent = w.jezyk || "kod";
      const kopiuj = nowy("button");
      kopiuj.type = "button";
      kopiuj.textContent = "Kopiuj";
      kopiuj.onclick = async () => {
        await globalny.navigator.clipboard.writeText(w.tekst);
        kopiuj.textContent = "Skopiowano";
        setTimeout(() => { kopiuj.textContent = "Kopiuj"; }, 1500);
      };
      naglowek.append(jezyk, kopiuj);
      const pre = nowy("pre");
      const kod = nowy("code");
      kod.textContent = w.tekst;
      pre.append(kod);
      ramka.append(naglowek, pre);
      if (dodatkiKodu && w.zamkniety) dodatkiKodu(w, naglowek, ramka);
      return ramka;
    }

    function blok(wezly, rodzic, zwarta) {
      let poAkapicie = false;
      for (const w of wezly) {
        if (w.t === "akapit") {
          if (zwarta) {
            if (poAkapicie) rodzic.append(nowy("br"));
            poAkapicie = true;
            linia(w.d, rodzic);
          } else {
            const e = nowy("p");
            linia(w.d, e);
            rodzic.append(e);
          }
        } else if (w.t === "naglowek") {
          const e = nowy("h" + Math.min(6, w.poziom + 2));
          linia(w.d, e);
          rodzic.append(e);
        } else if (w.t === "kod") rodzic.append(blokKodu(w));
        else if (w.t === "linia") rodzic.append(nowy("hr"));
        else if (w.t === "cytat") {
          const e = nowy("blockquote");
          blok(w.bloki, e, false);
          rodzic.append(e);
        } else if (w.t === "lista") {
          const e = nowy(w.numerowana ? "ol" : "ul");
          if (w.numerowana && w.start !== 1) e.start = w.start;
          for (const p of w.pozycje) {
            const li = nowy("li");
            if (p.pole !== undefined) {
              li.className = "zadanie";
              li.append(dok.createTextNode(p.pole ? "\u2611 " : "\u2610 "));
            }
            blok(p.bloki, li, !w.luzna);
            e.append(li);
          }
          rodzic.append(e);
        } else if (w.t === "tabela") {
          const ramka = nowy("div", "tabela");
          const tabela = nowy("table");
          const wiersz = (komorkiWiersza, nazwa) => {
            const tr = nowy("tr");
            komorkiWiersza.forEach((k, nr) => {
              const c = nowy(nazwa);
              if (w.wyrownanie[nr]) c.className = "do-" + w.wyrownanie[nr];
              linia(k, c);
              tr.append(c);
            });
            return tr;
          };
          const glowa = nowy("thead");
          glowa.append(wiersz(w.naglowki, "th"));
          const cialo = nowy("tbody");
          for (const k of w.wiersze) cialo.append(wiersz(k, "td"));
          tabela.append(glowa, cialo);
          ramka.append(tabela);
          rodzic.append(ramka);
        }
      }
    }

    const fragment = dok.createDocumentFragment();
    blok(drzewo(tekst), fragment, false);
    return fragment;
  }

  const Markdown = { drzewo, elementy };
  if (typeof module !== "undefined" && module.exports) module.exports = Markdown;
  else globalny.Markdown = Markdown;
})(typeof globalThis !== "undefined" ? globalThis : this);
