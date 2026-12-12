"use strict";

const $ = (id) => document.getElementById(id);
const { ikona } = Kontrolki;
const POLA_LADOWANIA = ["warstwy_gpu", "kontekst", "watki", "flash_attention", "kv_cache_k", "kv_cache_v",
  "paczka", "wczytywanie", "moe_na_procesorze", "przesuwanie_kontekstu", "rope_baza", "rope_skala",
  "limit_rozumowania", "kontekst_na_karcie"];
const LICZBY_LADOWANIA = ["kontekst", "watki", "paczka", "moe_na_procesorze", "rope_baza", "rope_skala",
  "limit_rozumowania"];
const POLA_ODPOWIEDZI = ["rozumowanie", "temperatura", "maks_dlugosc", "top_k", "top_p", "min_p",
  "kara_powtorzen", "zakres_kary", "kara_obecnosci", "seed", "kara_czestosci", "dry_mnoznik", "dry_podstawa",
  "dry_dlugosc", "dry_zakres", "mirostat", "mirostat_tau", "mirostat_eta", "typical_p", "top_n_sigma",
  "dynatemp_zakres", "dynatemp_wykladnik", "kolejnosc_samplerow", "xtc_prawdopodobienstwo", "xtc_prog",
  "teksty_stopu"];
// lists: the separator used to show the value in its field
const SEPARATORY_LIST = { teksty_stopu: "\n", kolejnosc_samplerow: ";" };
const OPISY_POZIOMOW = {
  minimal: "minimal (najkrótsze)",
  low: "low (krótkie)",
  medium: "medium (średnie)",
  high: "high (długie)",
  xhigh: "xhigh (bardzo długie)",
  max: "max (najdłuższe)",
};
const OPISY_WCZYTYWANIA = {
  auto: "automatycznie",
  mmap: "mapowanie pliku (mmap)",
  none: "zwykłe wczytanie, bez mmap",
  mlock: "trzymaj w RAM (mlock)",
  "mmap+mlock": "mapowanie i trzymanie w RAM",
};
const OPISY_ZRODEL = { model: "od autora", twoje: "zmienione", aplikacja: "" };

let modele = [];
let wybranyModel = "";     // id of the model chosen in the top bar
let rozmowa = null;        // current conversation: {id, tytul, instrukcja_systemowa, wiadomosci}
let generowanie = null;    // AbortController of the response in progress
let stanModelu = { stan: "brak" };
let instrukcjaDomyslna = "";
let katalogModeli = null;  // models directory as the server reports it
let kolejkaOdpowiedzi = Promise.resolve(); // requests about response settings, sent one at a time

// ---------- communication with the server ----------

async function api(metoda, sciezka, dane) {
  const opcje = { method: metoda, headers: {} };
  if (dane !== undefined) {
    opcje.headers["Content-Type"] = "application/json";
    opcje.body = JSON.stringify(dane);
  }
  const odp = await fetch("/api/" + sciezka, opcje);
  const wynik = await odp.json().catch(() => ({}));
  if (!odp.ok) throw new Error(wynik.blad || `Błąd ${odp.status}`);
  return wynik;
}

function pokazKomunikat(tekst) {
  $("komunikat").textContent = tekst || "";
  $("komunikat").hidden = !tekst;
}

function przyciskZIkona(nazwaIkony, opis) {
  const przycisk = document.createElement("button");
  przycisk.type = "button";
  przycisk.className = "ikona";
  przycisk.title = opis;
  przycisk.setAttribute("aria-label", opis);
  przycisk.append(ikona(nazwaIkony));
  return przycisk;
}

// ---------- model ----------

function rozmiar(bajty) {
  return (bajty / 1024 ** 3).toFixed(1).replace(".", ",") + " GB";
}

// A model's id is the path of its file inside the models folder, with "/" between the folders.
function nazwaModelu(id) {
  return id.slice(id.lastIndexOf("/") + 1).replace(/\.gguf$/i, "");
}

function folderModelu(id) {
  return id.slice(0, Math.max(0, id.lastIndexOf("/")));
}

async function wczytajModele() {
  const dane = await api("GET", "modele");
  modele = dane.modele;
  for (const id of ["kv_cache_k", "kv_cache_v"]) {
    $(id).replaceChildren(...dane.typy_kv_cache.map((t) => new Option(t, t)));
  }
  $("wczytywanie").replaceChildren(...dane.tryby_wczytywania.map((t) => new Option(OPISY_WCZYTYWANIA[t] || t, t)));
  if (!modele.some((m) => m.id === wybranyModel)) {
    const zaladowany = modele.find((m) => m.id === stanModelu.model);
    wybranyModel = (zaladowany || modele[0] || { id: "" }).id;
  }
  pokazWybranyModel();
  await wczytajOdpowiedz();
}

function wybierzModel(id) {
  Kontrolki.zamknijMenu();
  if (id === wybranyModel) return;
  wybranyModel = id;
  pokazWybranyModel();
  wczytajOdpowiedz();
}

function pokazWybranyModel() {
  let nazwa = modele.length ? "Wybierz model" : "Brak modeli";
  if (wybranyModel) nazwa = nazwaModelu(wybranyModel);
  $("nazwa-modelu").textContent = nazwa;
  $("model").title = wybranyModel;
  wypelnijLadowanie();
  pokazStanWybranego();
  pokazListeModeli();
}

// The list in the menu of the top bar: models whose path contains the text typed in the search field.
function pokazListeModeli() {
  const szukane = $("szukaj-modelu").value.trim().toLowerCase();
  const pasujace = modele.filter((m) => m.id.toLowerCase().includes(szukane));
  if (!pasujace.length) {
    const brak = document.createElement("p");
    brak.className = "brak";
    brak.textContent = modele.length ? "Żaden model nie pasuje do wyszukiwania." : "Brak plików .gguf w folderze modeli.";
    $("lista-modeli").replaceChildren(brak);
    return;
  }
  $("lista-modeli").replaceChildren(...pasujace.map((m) => {
    const opcja = document.createElement("button");
    opcja.type = "button";
    opcja.className = "opcja";
    opcja.setAttribute("role", "option");
    opcja.setAttribute("aria-selected", String(m.id === wybranyModel));
    opcja.title = m.id;
    const opis = document.createElement("span");
    const nazwa = document.createElement("span");
    nazwa.className = "nazwa-pliku";
    nazwa.textContent = nazwaModelu(m.id);
    const szczegoly = document.createElement("span");
    szczegoly.className = "opis-pliku";
    szczegoly.textContent = [folderModelu(m.id), rozmiar(m.rozmiar)].filter(Boolean).join(" · ");
    opis.append(nazwa, szczegoly);
    opcja.append(opis);
    if (stanModelu.stan === "gotowy" && stanModelu.model === m.id) {
      const zaladowany = document.createElement("span");
      zaladowany.className = "zaladowany";
      zaladowany.textContent = "załadowany";
      opcja.append(zaladowany);
    } else {
      opcja.append(ikona("haczyk"));
    }
    opcja.onclick = () => wybierzModel(m.id);
    return opcja;
  }));
}

function otworzMenuModeli() {
  const przycisk = $("model");
  if (przycisk.getAttribute("aria-expanded") === "true") {
    Kontrolki.zamknijMenu();
    return;
  }
  $("szukaj-modelu").value = "";
  pokazListeModeli();
  pokazZmianeFolderu(false);
  Kontrolki.pokazMenu($("menu-modeli"), przycisk, (menu) => {
    menu.hidden = true;
  });
  $("szukaj-modelu").focus();
}

function wypelnijLadowanie() {
  const m = modele.find((x) => x.id === wybranyModel);
  if (!m) return;
  for (const pole of POLA_LADOWANIA) {
    if ($(pole).type === "checkbox") $(pole).checked = m.ladowanie[pole];
    else $(pole).value = m.ladowanie[pole];
  }
  Kontrolki.odswiezListy();
}

function odczytajLadowanie() {
  const u = {};
  for (const pole of POLA_LADOWANIA) {
    if ($(pole).type === "checkbox") {
      u[pole] = $(pole).checked;
      continue;
    }
    const v = $(pole).value.trim();
    u[pole] = LICZBY_LADOWANIA.includes(pole) ? Number(v) : v;
  }
  if (/^\d+$/.test(u.warstwy_gpu)) u.warstwy_gpu = Number(u.warstwy_gpu);
  return u;
}

async function zaladuj() {
  const model = wybranyModel;
  if (!model) return;
  try {
    pokazStanModelu(await api("POST", "model/zaladuj", { model, ladowanie: odczytajLadowanie() }));
    const m = modele.find((x) => x.id === model);
    if (m) m.ladowanie = odczytajLadowanie();
  } catch (e) {
    pokazStanModelu({ stan: "blad", blad: e.message });
  }
}

async function zwolnij() {
  pokazStanModelu(await api("POST", "model/zwolnij", {}));
}

// State of the model the server runs: in the settings panel, with the end of llama-server's log after an error.
function pokazStanModelu(stan) {
  stanModelu = stan;
  const opis = {
    brak: "Brak załadowanego modelu",
    ladowanie: `Ładowanie: ${stan.model} …`,
    gotowy: `Gotowy: ${stan.model}`,
    blad: "Błąd ładowania",
  };
  $("stan-modelu").textContent = opis[stan.stan] || stan.stan;
  $("stan-zaladowanego").dataset.stan = stan.stan;
  const w = stan.stan === "gotowy" ? stan.warstwy : null;
  const szczegoly = [];
  if (stan.stan === "gotowy" && Number.isFinite(stan.kontekst)) szczegoly.push(`kontekst ${liczba(stan.kontekst)}`);
  if (w && w.na_karcie === w.wszystkie) szczegoly.push(`wszystkie warstwy (${w.wszystkie}) na karcie graficznej`);
  $("szczegoly-stanu").textContent = szczegoly.join(", ");
  $("blad-modelu").textContent = stan.blad || "";
  $("blad-modelu").hidden = !stan.blad;
  $("zaladuj").disabled = stan.stan === "ladowanie";
  $("zwolnij").disabled = stan.stan === "brak";
  const czesciowo = Boolean(w) && w.na_karcie < w.wszystkie;
  $("warstwy-na-karcie").hidden = !czesciowo;
  if (czesciowo) {
    $("warstwy-na-karcie").textContent = `Na karcie graficznej jest ${w.na_karcie} z ${w.wszystkie} warstw modelu, ` +
      "resztę liczy procesor (wolniej). Więcej zmieści się przy krótszym kontekście albo oszczędniejszym typie pamięci kontekstu.";
  }
  if (stan.stan === "blad") pokazUstawienia(true);
  pokazStanWybranego();
  pokazListeModeli();
  if ($("pusto")) $("pusto").textContent = opisPustejRozmowy();
  pokazMiernik();
  odswiezPrzyciski();
}

// State of the model chosen in the top bar. Another model may be the loaded one: then that one answers.
function pokazStanWybranego() {
  const s = stanModelu;
  const tenSam = s.model === wybranyModel;
  let stan = "brak";
  let opis = "Niezaładowany";
  if (s.stan === "ladowanie") {
    stan = "ladowanie";
    opis = tenSam ? "Ładowanie…" : `Ładowanie: ${nazwaModelu(s.model)}…`;
  } else if (s.stan === "blad") {
    stan = "blad";
    opis = "Błąd ładowania";
  } else if (s.stan === "gotowy" && tenSam) {
    stan = "gotowy";
    opis = "Gotowy";
  } else if (s.stan === "gotowy") {
    opis = `Niezaładowany, odpowiada ${nazwaModelu(s.model)}`;
  }
  $("stan-wybranego").dataset.stan = stan;
  $("opis-wybranego").textContent = opis;
  $("zaladuj-wybrany").hidden = !wybranyModel || s.stan === "ladowanie" || (s.stan === "gotowy" && tenSam);
}

function pokazZmianeFolderu(widoczna) {
  $("zmiana-folderu").hidden = !widoczna;
  $("pokaz-zmiane-folderu").hidden = widoczna;
  $("blad-katalogu").hidden = true;
  if (!widoczna) return;
  $("katalog_modeli").value = katalogModeli || "";
  $("katalog_modeli").focus();
}

function pokazKatalogModeli(katalog) {
  katalogModeli = katalog;
  $("sciezka-folderu").textContent = "Folder modeli: " + katalog;
}

async function zmienKatalog() {
  try {
    const wynik = await api("PUT", "katalog-modeli", { sciezka: $("katalog_modeli").value });
    pokazKatalogModeli(wynik.katalog_modeli);
    pokazZmianeFolderu(false);
    pokazStanModelu(wynik.model);
    await wczytajModele();
  } catch (e) {
    $("blad-katalogu").textContent = e.message;
    $("blad-katalogu").hidden = false;
  }
}

async function odswiezStan() {
  try {
    const stan = await api("GET", "stan");
    pokazKomunikat(stan.problem);
    if (stan.katalog_modeli !== katalogModeli) pokazKatalogModeli(stan.katalog_modeli);
    if (JSON.stringify(stan.model) !== JSON.stringify(stanModelu)) pokazStanModelu(stan.model);
  } catch (e) {
    pokazKomunikat("Brak połączenia z aplikacją. Czy okno z LocalMost jest nadal uruchomione?");
  }
}

// ---------- response settings ----------

function wypelnijRozumowanie(opcje) {
  const domyslne = "jak ustawia model" + (opcje.domyslny ? ` (${opcje.domyslny})` : "");
  const lista = [new Option(domyslne, ""), ...opcje.poziomy.map((p) => new Option(OPISY_POZIOMOW[p] || p, p))];
  if (opcje.wylaczanie) lista.push(new Option("wyłączone", "wylaczone"));
  $("rozumowanie").replaceChildren(...lista);
  $("pole-rozumowania").hidden = !opcje.poziomy.length && !opcje.wylaczanie;
}

function pokazOdpowiedz(dane) {
  wypelnijRozumowanie(dane.rozumowanie);
  for (const pole of POLA_ODPOWIEDZI) {
    const w = dane.wartosci[pole];
    if ($(pole) !== document.activeElement) $(pole).value = Array.isArray(w) ? w.join(SEPARATORY_LIST[pole]) : w;
    $("zrodlo-" + pole).textContent = OPISY_ZRODEL[dane.zrodla[pole]] || "";
    $("zrodlo-" + pole).className = "zrodlo " + dane.zrodla[pole];
  }
  Kontrolki.odswiezListy();
  $("blad-odpowiedzi").hidden = true;
}

function pokazBladOdpowiedzi(e) {
  $("blad-odpowiedzi").textContent = e.message;
  $("blad-odpowiedzi").hidden = false;
}

// Reads and changes of the response settings of the chosen model go to the server one at a time, so the
// answers come back in the order of the requests. An answer for a model that is no longer the chosen one
// is not shown.
function zapytajOOdpowiedz(zapytanie) {
  const model = wybranyModel;
  if (!model) return kolejkaOdpowiedzi;
  kolejkaOdpowiedzi = kolejkaOdpowiedzi.then(async () => {
    try {
      const dane = await zapytanie(model);
      if (wybranyModel === model) pokazOdpowiedz(dane);
    } catch (e) {
      pokazBladOdpowiedzi(e);
    }
  });
  return kolejkaOdpowiedzi;
}

function wczytajOdpowiedz() {
  return zapytajOOdpowiedz((model) => api("GET", "odpowiedz?model=" + encodeURIComponent(model)));
}

// zmiany: {field: value}; null removes the user's change and restores the recommended value
function zapiszZmiany(zmiany) {
  return zapytajOOdpowiedz((model) => api("PUT", "odpowiedz", { model, zmiany }));
}

function zmienPoleOdpowiedzi(pole) {
  const v = $(pole).value;
  let w;
  if (pole === "rozumowanie") {
    w = v === "" ? null : v;
  } else if (pole === "teksty_stopu") {
    const teksty = v.split("\n").map((t) => t.replace(/\r$/, "")).filter((t) => t !== "");
    w = teksty.length ? teksty : null;
  } else if (pole === "kolejnosc_samplerow") {
    const nazwy = v.split(/[;,\s]+/).filter((n) => n !== "");
    w = nazwy.length ? nazwy : null;
  } else {
    w = v.trim() === "" ? null : Number(v.replace(",", "."));
  }
  return zapiszZmiany({ [pole]: w });
}

function przywrocZalecane() {
  return zapiszZmiany(Object.fromEntries(POLA_ODPOWIEDZI.map((p) => [p, null])));
}

async function wczytajInstrukcje() {
  instrukcjaDomyslna = (await api("GET", "instrukcja")).tresc;
  if (!rozmowa && !$("instrukcja").value) $("instrukcja").value = instrukcjaDomyslna;
}

// ---------- conversations ----------

async function wczytajListe() {
  const lista = await api("GET", "rozmowy");
  $("lista-rozmow").replaceChildren(...lista.map((r) => {
    const li = document.createElement("li");
    if (rozmowa && r.id === rozmowa.id) li.className = "aktywna";
    const tytul = document.createElement("button");
    tytul.type = "button";
    tytul.className = "tytul";
    tytul.textContent = r.tytul || "(bez tytułu)";
    tytul.title = r.tytul;
    tytul.onclick = () => otworzRozmowe(r.id);
    const usun = przyciskZIkona("kosz", "Usuń rozmowę");
    usun.classList.add("usun");
    usun.onclick = () => usunRozmowe(r.id, r.tytul);
    li.append(tytul, usun);
    return li;
  }));
}

async function otworzRozmowe(id) {
  if (generowanie) return;
  rozmowa = await api("GET", "rozmowy/" + id);
  $("instrukcja").value = rozmowa.instrukcja_systemowa || "";
  pokazWiadomosci();
  wczytajListe();
}

function nowaRozmowa() {
  if (generowanie) return;
  rozmowa = null;
  $("instrukcja").value = instrukcjaDomyslna;
  pokazWiadomosci();
  wczytajListe();
  $("pole").focus();
}

async function usunRozmowe(id, tytul) {
  if (!confirm(`Usunąć rozmowę „${tytul || "(bez tytułu)"}”? Tego nie da się cofnąć.`)) return;
  await api("DELETE", "rozmowy/" + id);
  if (rozmowa && rozmowa.id === id) nowaRozmowa();
  else wczytajListe();
}

async function zapiszRozmowe() {
  if (!rozmowa) return;
  if (!rozmowa.tytul) {
    const pierwsza = rozmowa.wiadomosci.find((w) => w.rola === "user");
    if (pierwsza) rozmowa.tytul = pierwsza.tresc.trim().replace(/\s+/g, " ").slice(0, 60);
  }
  const { tytul, instrukcja_systemowa, wiadomosci } = rozmowa;
  try {
    await api("PUT", "rozmowy/" + rozmowa.id, { tytul, instrukcja_systemowa, wiadomosci });
  } catch (e) {
    pokazKomunikat("Nie udało się zapisać rozmowy: " + e.message);
  }
  wczytajListe();
}

// ---------- response statistics ----------

const OPISY_KONCA = {
  model: "model zakończył odpowiedź (EOS)",
  model_lub_tekst: "model zakończył odpowiedź (EOS albo tekst zatrzymania)",
  dlugosc: "osiągnięta maksymalna długość odpowiedzi",
  kontekst: "skończył się kontekst",
  zatrzymane: "zatrzymane przyciskiem",
  blad: "przerwane przez błąd",
  przerwane: "połączenie z modelem zostało przerwane",
};

function liczba(w, miejsca = 0) {
  return w.toLocaleString("pl-PL", { minimumFractionDigits: miejsca, maximumFractionDigits: miejsca });
}

// timings: the latest numbers from llama-server (tokens and times); koniec: a key from OPISY_KONCA, or undefined while in progress
function zbudujStatystyki(timings, pierwszyTokenS, czasS, koniec) {
  const s = {};
  if (timings) {
    if (Number.isFinite(timings.predicted_n)) s.tokeny = timings.predicted_n;
    if (Number.isFinite(timings.predicted_per_second)) s.tokeny_na_s = timings.predicted_per_second;
    if (Number.isFinite(timings.prompt_n)) s.tokeny_zapytania = timings.prompt_n + (timings.cache_n || 0);
  }
  if (pierwszyTokenS !== null) s.pierwszy_token_s = pierwszyTokenS;
  s.czas_s = czasS;
  if (Number.isFinite(stanModelu.kontekst)) s.kontekst = stanModelu.kontekst;
  if (koniec) s.koniec = koniec;
  return s;
}

function zajetyKontekst(s) {
  if (s.tokeny === undefined || s.tokeny_zapytania === undefined) return null;
  return s.tokeny + s.tokeny_zapytania;
}

function pokazStatystyki(element, s) {
  element.replaceChildren();
  element.hidden = !s;
  if (!s) return;
  const czesci = [];
  if (s.tokeny_na_s !== undefined) czesci.push([`${liczba(s.tokeny_na_s, 1)} tok/s`, "Szybkość pisania: tokeny na sekundę"]);
  if (s.tokeny !== undefined) czesci.push([`${liczba(s.tokeny)} tok.`, "Długość odpowiedzi w tokenach, razem z rozumowaniem"]);
  if (s.pierwszy_token_s !== undefined) {
    czesci.push([`pierwszy token po ${liczba(s.pierwszy_token_s, 1)} s`, "Czas od wysłania wiadomości do pierwszego tokenu: tyle model czytał rozmowę"]);
  }
  if (s.czas_s !== undefined) czesci.push([`razem ${liczba(s.czas_s, 1)} s`, "Czas od wysłania wiadomości do końca odpowiedzi"]);
  const zajete = zajetyKontekst(s);
  let malo = false;
  if (zajete !== null && s.kontekst && zajete > s.kontekst) {
    // possible only with context shift on: llama-server then skips the oldest part of the conversation
    malo = true;
    czesci.push([`kontekst: zapełniony (${liczba(s.kontekst)}), najstarsza część rozmowy jest pomijana`,
      "Rozmowa jest dłuższa niż kontekst. Model nie widzi już jej początku."]);
  } else if (zajete !== null && s.kontekst) {
    const zostalo = Math.max(0, Math.round(100 * (1 - zajete / s.kontekst)));
    malo = zostalo < 10;
    czesci.push([`kontekst: ${liczba(zajete)} z ${liczba(s.kontekst)} (zostało ${zostalo}%)`,
      "Ile pamięci rozmowy zajmują rozmowa i ta odpowiedź. Gdy się skończy, model przestaje pisać."]);
  } else if (zajete !== null) {
    czesci.push([`kontekst: ${liczba(zajete)} tok.`, "Ile tokenów zajmują rozmowa i ta odpowiedź"]);
  }
  if (s.koniec && OPISY_KONCA[s.koniec]) czesci.push([`koniec: ${OPISY_KONCA[s.koniec]}`, "Dlaczego model przestał pisać"]);
  for (const [tekst, opis] of czesci) {
    const span = document.createElement("span");
    span.textContent = tekst;
    span.title = opis;
    if (malo && tekst.startsWith("kontekst")) span.className = "malo";
    element.append(span);
  }
}

function ostatnieStatystyki() {
  const wiadomosci = rozmowa ? rozmowa.wiadomosci : [];
  for (let i = wiadomosci.length - 1; i >= 0; i--) {
    if (wiadomosci[i].statystyki) return wiadomosci[i].statystyki;
  }
  return null;
}

// The meter under the message field: how much of the model's context the conversation takes.
// biezace: statistics of the response in progress; until they have token counts, and without them,
// the meter shows the last finished response.
function pokazMiernik(biezace) {
  const s = biezace && zajetyKontekst(biezace) !== null ? biezace : ostatnieStatystyki();
  const zajete = s ? zajetyKontekst(s) : null;
  const kontekst = stanModelu.kontekst || (s && s.kontekst);
  if (zajete === null || !kontekst) {
    $("miernik").hidden = true;
    return;
  }
  const zostalo = Math.max(0, Math.round(100 * (1 - zajete / kontekst)));
  $("miernik-pasek").style.width = `${Math.min(100, (100 * zajete) / kontekst)}%`;
  $("miernik-tekst").textContent = `Kontekst: ${liczba(zajete)} z ${liczba(kontekst)}, zostało ${zostalo}%`;
  $("miernik").classList.toggle("malo", zostalo < 10);
  $("miernik").hidden = false;
}

// ---------- displaying messages ----------

// File extension for a code block, from the language written after the opening ``` (default: txt)
const ROZSZERZENIA = {
  html: "html", htm: "html", css: "css", js: "js", javascript: "js", ts: "ts", typescript: "ts", json: "json",
  py: "py", python: "py", md: "md", markdown: "md", svg: "svg", xml: "xml", sh: "sh", bash: "sh",
  ps1: "ps1", powershell: "ps1", bat: "bat", cmd: "bat", yaml: "yaml", yml: "yaml", toml: "toml", ini: "ini",
  sql: "sql", csv: "csv", c: "c", cpp: "cpp", java: "java", go: "go", rs: "rs", rust: "rs", php: "php",
};

function rodzajPodgladu(w) {
  const jezyk = w.jezyk.toLowerCase();
  if (jezyk === "html" || jezyk === "htm" || /^\s*(<!doctype html|<html[\s>])/i.test(w.tekst)) return "html";
  if (jezyk === "svg" || /^\s*<svg[\s>]/i.test(w.tekst)) return "svg";
  return null;
}

function zapiszJakoPlik(w) {
  const rodzaj = rodzajPodgladu(w);
  const rozszerzenie = ROZSZERZENIA[w.jezyk.toLowerCase()] || rodzaj || "txt";
  const adres = URL.createObjectURL(new Blob([w.tekst + "\n"], { type: "application/octet-stream" }));
  const odnosnik = document.createElement("a");
  odnosnik.href = adres;
  odnosnik.download = "odpowiedz." + rozszerzenie;
  odnosnik.click();
  setTimeout(() => URL.revokeObjectURL(adres), 10000);
}

// Buttons of a finished code block: saving it as a file and, for a page or a drawing, a preview.
// The preview is a separate document without access to the application or the network.
function dodatkiBlokuKodu(w, naglowek, ramka) {
  const przyciski = document.createElement("div");
  przyciski.className = "przyciski-kodu";
  const zapisz = document.createElement("button");
  zapisz.type = "button";
  zapisz.textContent = "Zapisz jako plik";
  zapisz.title = "Plik trafia do folderu pobierania przeglądarki";
  zapisz.onclick = () => zapiszJakoPlik(w);
  przyciski.append(naglowek.querySelector("button"), zapisz);
  const rodzaj = rodzajPodgladu(w);
  if (rodzaj) {
    const podglad = document.createElement("button");
    podglad.type = "button";
    podglad.textContent = "Podgląd";
    podglad.onclick = async () => {
      const otwarty = ramka.querySelector("iframe");
      if (otwarty) {
        otwarty.remove();
        podglad.textContent = "Podgląd";
        return;
      }
      try {
        const { adres } = await api("POST", "podglad", { tresc: w.tekst, rodzaj });
        const okno = document.createElement("iframe");
        okno.className = "podglad-kodu";
        okno.title = "Podgląd";
        okno.setAttribute("sandbox", "allow-scripts");
        okno.src = adres;
        naglowek.after(okno);
        podglad.textContent = "Ukryj podgląd";
      } catch (e) {
        pokazKomunikat("Nie udało się pokazać podglądu: " + e.message);
      }
    };
    przyciski.append(podglad);
  }
  naglowek.append(przyciski);
}

// The model's response is formatted (Markdown); the user's message stays exactly as it was typed.
function pokazTresc(element, w) {
  if (w.rola === "assistant") {
    element.classList.add("md");
    element.replaceChildren(Markdown.elementy(w.tresc, document, dodatkiBlokuKodu));
  } else {
    element.textContent = w.tresc;
  }
}

function elementWiadomosci(w, indeks) {
  const div = document.createElement("div");
  div.className = "wiadomosc " + w.rola;
  const szczegoly = document.createElement("details");
  szczegoly.className = "rozumowanie";
  const podsumowanie = document.createElement("summary");
  podsumowanie.append(ikona("strzalka"), "Rozumowanie modelu");
  const rozumowanie = document.createElement("div");
  szczegoly.append(podsumowanie, rozumowanie);
  szczegoly.hidden = !w.rozumowanie;
  rozumowanie.textContent = w.rozumowanie || "";
  const tresc = document.createElement("div");
  tresc.className = "tresc";
  pokazTresc(tresc, w);
  const blad = document.createElement("div");
  blad.className = "blad";
  const statystyki = document.createElement("div");
  statystyki.className = "statystyki";
  pokazStatystyki(statystyki, w.rola === "assistant" ? w.statystyki : null);
  const narzedzia = document.createElement("div");
  narzedzia.className = "narzedzia";
  const kopiuj = przyciskZIkona("kopiuj", "Kopiuj");
  kopiuj.onclick = async () => {
    await navigator.clipboard.writeText(w.tresc);
    kopiuj.replaceChildren(ikona("haczyk"));
    kopiuj.title = "Skopiowano";
    setTimeout(() => {
      kopiuj.replaceChildren(ikona("kopiuj"));
      kopiuj.title = "Kopiuj";
    }, 1500);
  };
  narzedzia.append(kopiuj);
  if (rozmowa && indeks === rozmowa.wiadomosci.length - 1) {
    const ponownie = przyciskZIkona("ponownie", w.rola === "assistant" ? "Wygeneruj ponownie" : "Wyślij ponownie");
    ponownie.classList.add("ponownie");
    ponownie.onclick = wygenerujPonownie;
    narzedzia.append(ponownie);
  }
  div.append(szczegoly, tresc, blad, statystyki, narzedzia);
  return { div, tresc, rozumowanie, szczegoly, blad, statystyki };
}

function opisPustejRozmowy() {
  if (stanModelu.stan === "gotowy") return `Model ${nazwaModelu(stanModelu.model)} jest gotowy. Napisz wiadomość poniżej.`;
  return "Wybierz model u góry i kliknij Załaduj, potem napisz wiadomość.";
}

function pokazWiadomosci() {
  const lista = rozmowa ? rozmowa.wiadomosci : [];
  $("watek").classList.toggle("pusty", !lista.length);
  pokazMiernik();
  if (!lista.length) {
    const pusta = document.createElement("div");
    pusta.className = "pusta";
    const tytul = document.createElement("h1");
    tytul.textContent = "Nowa rozmowa";
    const opis = document.createElement("p");
    opis.id = "pusto";
    opis.textContent = opisPustejRozmowy();
    pusta.append(tytul, opis);
    $("wiadomosci").replaceChildren(pusta);
  } else {
    $("wiadomosci").replaceChildren(...lista.map((w, i) => elementWiadomosci(w, i).div));
    $("watek").scrollTop = $("watek").scrollHeight;
  }
  odswiezPrzyciski();
}

function odswiezPrzyciski() {
  const trwa = generowanie !== null;
  $("wyslij").hidden = trwa;
  $("wyslij").disabled = stanModelu.stan !== "gotowy";
  $("zatrzymaj").hidden = !trwa;
  for (const b of document.querySelectorAll(".ponownie")) b.disabled = trwa || stanModelu.stan !== "gotowy";
}

// The message field grows with the text, up to the height limit set in the style sheet.
function dopasujPole() {
  $("pole").style.height = "auto";
  $("pole").style.height = $("pole").scrollHeight + "px";
}

// ---------- sending and receiving the stream ----------

async function wyslij(e) {
  e && e.preventDefault();
  const tekst = $("pole").value;
  if (!tekst.trim() || generowanie || stanModelu.stan !== "gotowy") return;
  if (!rozmowa) {
    rozmowa = await api("POST", "rozmowy", {});
    rozmowa.instrukcja_systemowa = $("instrukcja").value;
  }
  rozmowa.wiadomosci.push({ rola: "user", tresc: tekst });
  $("pole").value = "";
  dopasujPole();
  await generuj();
}

async function wygenerujPonownie() {
  if (generowanie || !rozmowa) return;
  const ostatnia = rozmowa.wiadomosci[rozmowa.wiadomosci.length - 1];
  if (ostatnia && ostatnia.rola === "assistant") rozmowa.wiadomosci.pop();
  await generuj();
}

async function generuj() {
  const doWyslania = rozmowa.wiadomosci.map(({ rola, tresc }) => ({ rola, tresc }));
  const odpowiedz = { rola: "assistant", tresc: "", rozumowanie: "" };
  rozmowa.wiadomosci.push(odpowiedz);
  pokazWiadomosci();
  const el = elementWiadomosci(odpowiedz, -1);
  $("wiadomosci").lastChild.replaceWith(el.div);
  generowanie = new AbortController();
  odswiezPrzyciski();
  const start = performance.now();
  const sekundy = () => (performance.now() - start) / 1000;
  let timings = null;
  let pierwszyTokenS = null;
  let powod = null;          // finish_reason from llama-server
  let tekstyStopu = false;
  let koniec = "przerwane";
  try {
    const odp = await fetch("/api/czat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ wiadomosci: doWyslania, instrukcja_systemowa: rozmowa.instrukcja_systemowa }),
      signal: generowanie.signal,
    });
    if (!odp.ok) {
      const wynik = await odp.json().catch(() => ({}));
      throw new Error(wynik.blad || `Błąd ${odp.status}`);
    }
    tekstyStopu = odp.headers.get("X-Teksty-Zatrzymania") === "tak";
    // Formatting the whole response after every token would be too costly for long responses,
    // so the view is refreshed every so often; the longer formatting takes, the less often.
    let zaplanowane = false;
    let przerwa = 60;
    const odswiez = () => {
      zaplanowane = false;
      const k = $("watek");
      const naDole = k.scrollHeight - k.scrollTop - k.clientHeight < 120;
      const start = performance.now();
      pokazTresc(el.tresc, odpowiedz);
      przerwa = Math.max(60, 4 * (performance.now() - start));
      el.rozumowanie.textContent = odpowiedz.rozumowanie;
      el.szczegoly.hidden = !odpowiedz.rozumowanie;
      const statystyki = zbudujStatystyki(timings, pierwszyTokenS, sekundy());
      pokazStatystyki(el.statystyki, statystyki);
      pokazMiernik(statystyki);
      if (naDole) k.scrollTop = k.scrollHeight;
    };
    await czytajStrumien(odp.body, (fragment) => {
      if (fragment.timings) timings = fragment.timings;
      const wybor = fragment.choices && fragment.choices[0];
      if (!wybor) return;
      if (wybor.finish_reason) powod = wybor.finish_reason;
      const delta = wybor.delta || {};
      if ((delta.content || delta.reasoning_content) && pierwszyTokenS === null) pierwszyTokenS = sekundy();
      if (delta.content) odpowiedz.tresc += delta.content;
      if (delta.reasoning_content) odpowiedz.rozumowanie += delta.reasoning_content;
      if (!zaplanowane) {
        zaplanowane = true;
        setTimeout(odswiez, przerwa);
      }
    });
    if (powod === "stop") koniec = tekstyStopu ? "model_lub_tekst" : "model";
    else if (powod === "length") {
      const s = zbudujStatystyki(timings, null, 0);
      const zajete = zajetyKontekst(s);
      koniec = zajete !== null && s.kontekst && zajete >= s.kontekst - 1 ? "kontekst" : "dlugosc";
    }
  } catch (e) {
    if (e.name === "AbortError") koniec = "zatrzymane";
    else {
      koniec = "blad";
      el.blad.textContent = e.message;
    }
  } finally {
    generowanie = null;
    odpowiedz.statystyki = zbudujStatystyki(timings, pierwszyTokenS, sekundy(), koniec);
    if (!odpowiedz.rozumowanie) delete odpowiedz.rozumowanie;
    if (!odpowiedz.tresc && !odpowiedz.rozumowanie) {
      rozmowa.wiadomosci.pop();  // an empty response (an error before the first word) is not saved
    }
    await zapiszRozmowe();
    const blad = el.blad.textContent;
    pokazWiadomosci();
    if (blad) {
      const b = document.createElement("div");
      b.className = "wiadomosc";
      const t = document.createElement("div");
      t.className = "blad";
      t.textContent = blad;
      b.append(t);
      $("wiadomosci").append(b);
    }
    odswiezPrzyciski();
  }
}

async function czytajStrumien(strumien, naFragment) {
  const czytnik = strumien.getReader();
  const dekoder = new TextDecoder();
  let bufor = "";
  for (;;) {
    const { value, done } = await czytnik.read();
    if (done) break;
    bufor += dekoder.decode(value, { stream: true });
    const linie = bufor.split("\n");
    bufor = linie.pop();
    for (const linia of linie) {
      if (!linia.startsWith("data: ")) continue;
      const dane = linia.slice(6).trim();
      if (dane === "[DONE]") return;
      const obiekt = JSON.parse(dane);
      if (obiekt.error) throw new Error(obiekt.error.message || JSON.stringify(obiekt.error));
      naFragment(obiekt);
    }
  }
}

// ---------- closing the application ----------

let odswiezanie = null;

async function zamknijAplikacje() {
  if (!confirm("Zamknąć LocalMost? Model zostanie zwolniony z pamięci.")) return;
  if (generowanie) generowanie.abort();
  clearInterval(odswiezanie);
  try {
    await api("POST", "zamknij", {});
  } catch (e) {
    pokazKomunikat("Nie udało się zamknąć aplikacji: " + e.message);
    odswiezanie = setInterval(odswiezStan, 1500);
    return;
  }
  const koniec = document.createElement("div");
  koniec.id = "zamknieta";
  const tytul = document.createElement("h1");
  tytul.textContent = "LocalMost został zamknięty";
  const opis = document.createElement("p");
  opis.textContent = "Model został zwolniony z pamięci. Możesz zamknąć tę kartę.";
  koniec.append(tytul, opis);
  document.body.replaceChildren(koniec);
  document.title = "LocalMost (zamknięty)";
}

// ---------- side panels ----------

const KLUCZ_UKLADU = "localmost-uklad";
const SZEROKOSCI_PANELI = {
  lewy: { zmienna: "--lewy", min: 200, max: 440, kierunek: 1 },
  prawy: { zmienna: "--prawy", min: 300, max: 620, kierunek: -1 },
};
// Kept in the browser's storage: widths of the side panels in pixels (null: the default width)
// and whether the settings panel is shown.
const uklad = { lewy: null, prawy: null, ustawienia: true };

function wczytajUklad() {
  let zapisany = null;
  try {
    zapisany = JSON.parse(localStorage.getItem(KLUCZ_UKLADU));
  } catch (e) {
    // storage unavailable or damaged: the default layout stays
  }
  if (!zapisany || typeof zapisany !== "object") return;
  for (const [panel, { min, max }] of Object.entries(SZEROKOSCI_PANELI)) {
    if (Number.isFinite(zapisany[panel])) uklad[panel] = Math.max(min, Math.min(max, zapisany[panel]));
  }
  if (typeof zapisany.ustawienia === "boolean") uklad.ustawienia = zapisany.ustawienia;
}

function zapiszUklad() {
  try {
    localStorage.setItem(KLUCZ_UKLADU, JSON.stringify(uklad));
  } catch (e) {
    // without storage the layout lasts until the page is closed
  }
}

function pokazUstawienia(widoczne) {
  $("panel-ustawien").hidden = !widoczne;
  $("przycisk-ustawien").setAttribute("aria-pressed", String(widoczne));
  if (uklad.ustawienia === widoczne) return;
  uklad.ustawienia = widoczne;
  zapiszUklad();
}

function przygotujPanele() {
  wczytajUklad();
  const uchwyty = { lewy: $("uchwyt-rozmow"), prawy: $("uchwyt-ustawien") };
  for (const [panel, opcje] of Object.entries(SZEROKOSCI_PANELI)) {
    if (uklad[panel] !== null) document.documentElement.style.setProperty(opcje.zmienna, uklad[panel] + "px");
    Kontrolki.zmianaSzerokosci(uchwyty[panel], {
      ...opcje,
      poZmianie: (szerokosc) => {
        uklad[panel] = szerokosc;
        zapiszUklad();
      },
    });
  }
  pokazUstawienia(uklad.ustawienia);
  $("przycisk-ustawien").onclick = () => pokazUstawienia($("panel-ustawien").hidden);
  $("zamknij-ustawienia").onclick = () => pokazUstawienia(false);
}

// ---------- help for the settings ----------

function otworzInstrukcje(pole) {
  const karta = window.open("/instrukcja#" + pole, "localmost-instrukcja");
  if (karta) karta.focus();
}

// Every setting gets a question mark: pointing at it shows one sentence, a click opens the manual at that setting.
function dodajZnakiPomocy() {
  const hasla = new Map(POMOC.flatMap((temat) => temat.czesci.flatMap((czesc) => czesc.pola)).map((h) => [h.pole, h]));
  for (const wiersz of document.querySelectorAll(".wiersz")) {
    const haslo = hasla.get(wiersz.dataset.pomoc || wiersz.querySelector("input, select, textarea").id);
    const znak = document.createElement("button");
    znak.type = "button";
    znak.className = "pomoc";
    znak.textContent = "?";
    znak.setAttribute("aria-label", `Pomoc: ${haslo.tytul}. ${haslo.krotko}`);
    for (const zdarzenie of ["mouseenter", "focus"]) {
      znak.addEventListener(zdarzenie, () => Kontrolki.pokazDymek(znak, haslo.krotko));
    }
    for (const zdarzenie of ["mouseleave", "blur"]) znak.addEventListener(zdarzenie, Kontrolki.ukryjDymek);
    znak.onclick = () => {
      Kontrolki.ukryjDymek();
      otworzInstrukcje(haslo.pole);
    };
    wiersz.querySelector(".nazwa").after(znak);
  }
}

// ---------- appearance settings ----------

function pokazWyglad() {
  const wyglad = Wyglad.odczytaj();
  const motyw = Wyglad.motyw();
  for (const przycisk of document.querySelectorAll("[data-wyglad] button")) {
    przycisk.setAttribute("aria-checked", String(wyglad[przycisk.parentElement.dataset.wyglad] === przycisk.dataset.wartosc));
  }
  for (const kolko of $("kolory").querySelectorAll("button")) {
    const klucz = kolko.dataset.kolor;
    kolko.setAttribute("aria-checked", String(klucz === wyglad.kolor));
    kolko.style.setProperty("--kolor", klucz === "neutralny" ? "var(--tekst)" : Wyglad.KOLORY[klucz][motyw]);
  }
  const wlasny = wyglad.kolor.startsWith("#");
  $("wlasny-kolor").parentElement.classList.toggle("wybrany", wlasny);
  if (wlasny) {
    $("wlasny-kolor").parentElement.style.setProperty("--kolor", wyglad.kolor);
    $("wlasny-kolor").value = wyglad.kolor;
  }
}

function przygotujWyglad() {
  const kolko = (klucz, nazwa) => {
    const przycisk = document.createElement("button");
    przycisk.type = "button";
    przycisk.dataset.kolor = klucz;
    przycisk.title = nazwa;
    przycisk.setAttribute("role", "radio");
    przycisk.setAttribute("aria-label", nazwa);
    przycisk.onclick = () => Wyglad.ustaw("kolor", klucz);
    return przycisk;
  };
  const wlasny = document.createElement("label");
  wlasny.title = "Własny kolor";
  const pole = document.createElement("input");
  pole.type = "color";
  pole.id = "wlasny-kolor";
  pole.setAttribute("aria-label", "Własny kolor przycisków");
  pole.addEventListener("input", () => Wyglad.ustaw("kolor", pole.value));
  wlasny.append(pole);
  $("kolory").append(kolko("neutralny", "Neutralny"),
    ...Object.entries(Wyglad.KOLORY).map(([klucz, kolor]) => kolko(klucz, kolor.nazwa)), wlasny);
  for (const przycisk of document.querySelectorAll("[data-wyglad] button")) {
    przycisk.onclick = () => Wyglad.ustaw(przycisk.parentElement.dataset.wyglad, przycisk.dataset.wartosc);
  }
  $("wyglad-domyslny").onclick = Wyglad.przywroc;
  Wyglad.poZmianie(pokazWyglad);
  pokazWyglad();
}

// ---------- start ----------

function start() {
  przygotujPanele();
  dodajZnakiPomocy();
  przygotujWyglad();
  for (const lista of document.querySelectorAll(".wiersz select")) Kontrolki.listaWyboru(lista);
  pokazWiadomosci();

  $("formularz").addEventListener("submit", wyslij);
  $("pole").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) wyslij(e);
  });
  $("pole").addEventListener("input", dopasujPole);
  $("zatrzymaj").onclick = () => generowanie && generowanie.abort();
  $("nowa-rozmowa").onclick = nowaRozmowa;
  $("model").onclick = otworzMenuModeli;
  $("szukaj-modelu").addEventListener("input", pokazListeModeli);
  $("pokaz-zmiane-folderu").onclick = () => pokazZmianeFolderu(true);
  $("zaladuj-wybrany").onclick = zaladuj;
  $("zaladuj").onclick = zaladuj;
  $("zwolnij").onclick = zwolnij;
  $("zmien-katalog").onclick = zmienKatalog;
  $("katalog_modeli").addEventListener("keydown", (e) => {
    if (e.key === "Enter") zmienKatalog();
  });
  $("zamknij-aplikacje").onclick = zamknijAplikacje;
  for (const pole of POLA_ODPOWIEDZI) $(pole).addEventListener("change", () => zmienPoleOdpowiedzi(pole));
  $("przywroc-zalecane").onclick = przywrocZalecane;
  $("instrukcja").addEventListener("change", async () => {
    const tresc = $("instrukcja").value;
    try {
      await api("PUT", "instrukcja", { tresc });
      instrukcjaDomyslna = tresc;
    } catch (e) {
      pokazKomunikat("Nie udało się zapamiętać instrukcji: " + e.message);
    }
    if (!rozmowa) return;
    rozmowa.instrukcja_systemowa = tresc;
    if (!generowanie) zapiszRozmowe();
  });

  odswiezStan()
    .then(() => Promise.all([wczytajModele(), wczytajInstrukcje(), wczytajListe()]))
    .catch((e) => pokazKomunikat(e.message));
  odswiezanie = setInterval(odswiezStan, 1500);
}

start();
