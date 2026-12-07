"use strict";

const $ = (id) => document.getElementById(id);
const POLA_LADOWANIA = ["warstwy_gpu", "kontekst", "watki", "flash_attention", "kv_cache_k", "kv_cache_v",
  "paczka", "wczytywanie", "moe_na_procesorze", "przesuwanie_kontekstu", "rope_baza", "rope_skala"];
const LICZBY_LADOWANIA = ["kontekst", "watki", "paczka", "moe_na_procesorze", "rope_baza", "rope_skala"];
const POLA_ODPOWIEDZI = ["rozumowanie", "temperatura", "maks_dlugosc", "top_k", "top_p", "min_p",
  "kara_powtorzen", "zakres_kary", "kara_obecnosci", "seed", "xtc_prawdopodobienstwo", "xtc_prog",
  "teksty_stopu"];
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
let rozmowa = null;        // bieżąca rozmowa: {id, tytul, instrukcja_systemowa, wiadomosci}
let generowanie = null;    // AbortController trwającej odpowiedzi
let stanModelu = { stan: "brak" };
let odpowiedzModelu = null; // ustawienia odpowiedzi wybranego modelu: {model, wartosci, zrodla}
let instrukcjaDomyslna = "";
let kolejkaZmian = Promise.resolve(); // zmiany ustawień odpowiedzi idą do serwera po kolei

// ---------- komunikacja z serwerem ----------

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

// ---------- model ----------

function rozmiar(bajty) {
  return (bajty / 1024 ** 3).toFixed(1).replace(".", ",") + " GB";
}

async function wczytajModele() {
  const dane = await api("GET", "modele");
  modele = dane.modele;
  for (const id of ["kv_cache_k", "kv_cache_v"]) {
    $(id).replaceChildren(...dane.typy_kv_cache.map((t) => new Option(t, t)));
  }
  $("wczytywanie").replaceChildren(...dane.tryby_wczytywania.map((t) => new Option(OPISY_WCZYTYWANIA[t] || t, t)));
  const wybrany = $("model").value || stanModelu.model;
  $("model").replaceChildren(...modele.map((m) => new Option(`${m.id} (${rozmiar(m.rozmiar)})`, m.id)));
  if (!modele.length) {
    $("model").append(new Option("Brak plików .gguf w katalogu modeli", ""));
  }
  if (wybrany && modele.some((m) => m.id === wybrany)) $("model").value = wybrany;
  wypelnijLadowanie();
  await wczytajOdpowiedz();
}

function wypelnijLadowanie() {
  const m = modele.find((x) => x.id === $("model").value);
  if (!m) return;
  for (const pole of POLA_LADOWANIA) {
    if ($(pole).type === "checkbox") $(pole).checked = m.ladowanie[pole];
    else $(pole).value = m.ladowanie[pole];
  }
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
  const model = $("model").value;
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

function pokazStanModelu(stan) {
  stanModelu = stan;
  const opis = {
    brak: "Brak załadowanego modelu",
    ladowanie: `Ładowanie: ${stan.model} …`,
    gotowy: `Gotowy: ${stan.model}`,
    blad: "Błąd ładowania",
  };
  $("stan-modelu").textContent = opis[stan.stan] || stan.stan;
  $("stan-modelu").className = "stan " + stan.stan;
  $("blad-modelu").textContent = stan.blad || "";
  $("blad-modelu").hidden = !stan.blad;
  $("zaladuj").disabled = stan.stan === "ladowanie";
  $("zwolnij").disabled = stan.stan === "brak";
  odswiezPrzyciski();
}

async function odswiezStan() {
  try {
    const stan = await api("GET", "stan");
    pokazKomunikat(stan.problem);
    if (JSON.stringify(stan.model) !== JSON.stringify(stanModelu)) pokazStanModelu(stan.model);
  } catch (e) {
    pokazKomunikat("Brak połączenia z aplikacją. Czy okno z LocalMost jest nadal uruchomione?");
  }
}

// ---------- ustawienia odpowiedzi ----------

function wypelnijRozumowanie(opcje) {
  const domyslne = "jak ustawia model" + (opcje.domyslny ? ` (${opcje.domyslny})` : "");
  const lista = [new Option(domyslne, ""), ...opcje.poziomy.map((p) => new Option(OPISY_POZIOMOW[p] || p, p))];
  if (opcje.wylaczanie) lista.push(new Option("wyłączone", "wylaczone"));
  $("rozumowanie").replaceChildren(...lista);
  $("pole-rozumowania").hidden = !opcje.poziomy.length && !opcje.wylaczanie;
}

function pokazOdpowiedz(dane) {
  odpowiedzModelu = dane;
  if ($("rozumowanie") !== document.activeElement) wypelnijRozumowanie(dane.rozumowanie);
  for (const pole of POLA_ODPOWIEDZI) {
    const w = dane.wartosci[pole];
    if ($(pole) !== document.activeElement) $(pole).value = Array.isArray(w) ? w.join("\n") : w;
    $("zrodlo-" + pole).textContent = OPISY_ZRODEL[dane.zrodla[pole]] || "";
  }
  $("blad-odpowiedzi").hidden = true;
}

function pokazBladOdpowiedzi(e) {
  $("blad-odpowiedzi").textContent = e.message;
  $("blad-odpowiedzi").hidden = false;
}

async function wczytajOdpowiedz() {
  const model = $("model").value;
  if (!model) return;
  try {
    pokazOdpowiedz(await api("GET", "odpowiedz?model=" + encodeURIComponent(model)));
  } catch (e) {
    pokazBladOdpowiedzi(e);
  }
}

// zmiany: {pole: wartość}; null usuwa zmianę użytkownika i przywraca wartość zalecaną
function zapiszZmiany(zmiany) {
  if (!odpowiedzModelu) return kolejkaZmian;
  const model = odpowiedzModelu.model;
  kolejkaZmian = kolejkaZmian.then(async () => {
    try {
      const dane = await api("PUT", "odpowiedz", { model, zmiany });
      if ($("model").value === model) pokazOdpowiedz(dane);
    } catch (e) {
      pokazBladOdpowiedzi(e);
    }
  });
  return kolejkaZmian;
}

function zmienPoleOdpowiedzi(pole) {
  const v = $(pole).value;
  let w;
  if (pole === "rozumowanie") {
    w = v === "" ? null : v;
  } else if (pole === "teksty_stopu") {
    const teksty = v.split("\n").map((t) => t.replace(/\r$/, "")).filter((t) => t !== "");
    w = teksty.length ? teksty : null;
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

// ---------- rozmowy ----------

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
    const usun = document.createElement("button");
    usun.type = "button";
    usun.className = "usun";
    usun.textContent = "×";
    usun.title = "Usuń rozmowę";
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

// ---------- wyświetlanie wiadomości ----------

function elementWiadomosci(w, indeks) {
  const div = document.createElement("div");
  div.className = "wiadomosc " + w.rola;
  const szczegoly = document.createElement("details");
  const podsumowanie = document.createElement("summary");
  podsumowanie.textContent = "Rozumowanie modelu";
  const rozumowanie = document.createElement("div");
  szczegoly.append(podsumowanie, rozumowanie);
  szczegoly.hidden = !w.rozumowanie;
  rozumowanie.textContent = w.rozumowanie || "";
  const tresc = document.createElement("div");
  tresc.className = "tresc";
  tresc.textContent = w.tresc;
  const blad = document.createElement("div");
  blad.className = "blad";
  const narzedzia = document.createElement("div");
  narzedzia.className = "narzedzia";
  const kopiuj = document.createElement("button");
  kopiuj.type = "button";
  kopiuj.textContent = "Kopiuj";
  kopiuj.onclick = async () => {
    await navigator.clipboard.writeText(tresc.textContent);
    kopiuj.textContent = "Skopiowano";
    setTimeout(() => (kopiuj.textContent = "Kopiuj"), 1500);
  };
  narzedzia.append(kopiuj);
  if (rozmowa && indeks === rozmowa.wiadomosci.length - 1) {
    const ponownie = document.createElement("button");
    ponownie.type = "button";
    ponownie.textContent = w.rola === "assistant" ? "Wygeneruj ponownie" : "Wyślij ponownie";
    ponownie.className = "ponownie";
    ponownie.onclick = wygenerujPonownie;
    narzedzia.append(ponownie);
  }
  div.append(szczegoly, tresc, blad, narzedzia);
  return { div, tresc, rozumowanie, szczegoly, blad };
}

function pokazWiadomosci() {
  const kontener = $("wiadomosci");
  const lista = rozmowa ? rozmowa.wiadomosci : [];
  if (!lista.length) {
    const p = document.createElement("p");
    p.id = "pusto";
    p.textContent = "Wybierz i załaduj model po prawej, potem napisz wiadomość.";
    kontener.replaceChildren(p);
    return;
  }
  kontener.replaceChildren(...lista.map((w, i) => elementWiadomosci(w, i).div));
  kontener.scrollTop = kontener.scrollHeight;
  odswiezPrzyciski();
}

function odswiezPrzyciski() {
  const trwa = generowanie !== null;
  $("wyslij").disabled = trwa || stanModelu.stan !== "gotowy";
  $("zatrzymaj").hidden = !trwa;
  for (const b of document.querySelectorAll(".ponownie")) b.disabled = trwa || stanModelu.stan !== "gotowy";
}

// ---------- wysyłanie i odbiór strumienia ----------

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
    await czytajStrumien(odp.body, (delta) => {
      if (delta.content) odpowiedz.tresc += delta.content;
      if (delta.reasoning_content) odpowiedz.rozumowanie += delta.reasoning_content;
      el.tresc.textContent = odpowiedz.tresc;
      el.rozumowanie.textContent = odpowiedz.rozumowanie;
      el.szczegoly.hidden = !odpowiedz.rozumowanie;
      const k = $("wiadomosci");
      if (k.scrollHeight - k.scrollTop - k.clientHeight < 120) k.scrollTop = k.scrollHeight;
    });
  } catch (e) {
    if (e.name !== "AbortError") el.blad.textContent = e.message;
  } finally {
    generowanie = null;
    if (!odpowiedz.rozumowanie) delete odpowiedz.rozumowanie;
    if (!odpowiedz.tresc && !odpowiedz.rozumowanie) {
      rozmowa.wiadomosci.pop();  // pusta odpowiedź (błąd przed pierwszym słowem) nie trafia do zapisu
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

async function czytajStrumien(strumien, naDelte) {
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
      const wybor = obiekt.choices && obiekt.choices[0];
      if (wybor && wybor.delta) naDelte(wybor.delta);
    }
  }
}

// ---------- zamykanie aplikacji ----------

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

// ---------- start ----------

function start() {
  $("formularz").addEventListener("submit", wyslij);
  $("pole").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) wyslij(e);
  });
  $("zatrzymaj").onclick = () => generowanie && generowanie.abort();
  $("nowa-rozmowa").onclick = nowaRozmowa;
  $("model").onchange = () => {
    wypelnijLadowanie();
    wczytajOdpowiedz();
  };
  $("zaladuj").onclick = zaladuj;
  $("zwolnij").onclick = zwolnij;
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
