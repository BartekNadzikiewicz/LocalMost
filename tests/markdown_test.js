"use strict";
// Tests for web/markdown.js. Run: node tests/markdown_test.js (or through tests/test_markdown.py).

const assert = require("assert");
const path = require("path");
const Markdown = require(path.join(__dirname, "..", "web", "markdown.js"));

// The simplest stand-in for the browser document: as much as Markdown.elementy uses.
function wezel(nazwa) {
  return {
    nazwa, dzieci: [], atrybuty: {},
    get childNodes() { return this.dzieci; },
    append(...nowe) { this.dzieci.push(...nowe); },
    set className(w) { this.atrybuty.class = w; },
    set textContent(w) { this.dzieci = [{ tekst: String(w) }]; },
    set href(w) { this.atrybuty.href = w; },
    set title(w) { this.atrybuty.title = w; },
    set target(w) { this.atrybuty.target = w; },
    set rel(w) { this.atrybuty.rel = w; },
    set start(w) { this.atrybuty.start = w; },
    set type(w) { this.atrybuty.type = w; },
    set innerHTML(w) { throw new Error("innerHTML jest zabronione"); },
  };
}
const dokument = {
  createElement: wezel,
  createTextNode: (tekst) => ({ tekst }),
  createDocumentFragment: () => wezel("#"),
};
const POMIJANE = new Set(["title", "target", "rel", "type"]);
function html(w) {
  if (w.tekst !== undefined) return w.tekst.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const srodek = w.dzieci.map(html).join("");
  if (w.nazwa === "#") return srodek;
  const atrybuty = Object.entries(w.atrybuty).filter(([k]) => !POMIJANE.has(k)).map(([k, v]) => ` ${k}="${v}"`).join("");
  return ["br", "hr"].includes(w.nazwa) ? `<${w.nazwa}>` : `<${w.nazwa}${atrybuty}>${srodek}</${w.nazwa}>`;
}
const md = (tekst) => html(Markdown.elementy(tekst, dokument));

let liczba = 0;
function test(nazwa, tekst, oczekiwane) {
  liczba += 1;
  assert.strictEqual(md(tekst), oczekiwane, nazwa);
}

// --- inline text ---
test("pogrubienie", "To jest **ważne** słowo", "<p>To jest <strong>ważne</strong> słowo</p>");
test("pogrubienie podkreśleniami", "__ważne__", "<p><strong>ważne</strong></p>");
test("kursywa", "*raz* i _dwa_", "<p><em>raz</em> i <em>dwa</em></p>");
test("pogrubienie z kursywą", "***oba***", "<p><strong><em>oba</em></strong></p>");
test("kursywa w pogrubieniu", "**a *b* c**", "<p><strong>a <em>b</em> c</strong></p>");
test("pogrubienie w kursywie", "*a **b** c*", "<p><em>a <strong>b</strong> c</em></p>");
test("przekreślenie", "~~stare~~ nowe", "<p><del>stare</del> nowe</p>");
test("pogrubienie z dwukropkiem", "**Uwaga:** tekst", "<p><strong>Uwaga:</strong> tekst</p>");
test("polskie znaki przy podkreśleniu", "żółć_gęś_jaźń", "<p>żółć_gęś_jaźń</p>");
test("nazwy z podkreśleniami", "plik moja_zmienna_x i __init__.py", "<p>plik moja_zmienna_x i <strong>init</strong>.py</p>");
test("mnożenie ze spacjami", "2 * 3 * 4 = 24", "<p>2 * 3 * 4 = 24</p>");
test("niezamknięte pogrubienie (w trakcie pisania)", "To jest **niedokończ", "<p>To jest **niedokończ</p>");
test("gwiazdka bez pary", "a * b i *c", "<p>a * b i *c</p>");
test("kod w linii", "użyj `git pull` teraz", "<p>użyj <code>git pull</code> teraz</p>");
test("kod chroni gwiazdki", "`**nie**` i **tak**", "<p><code>**nie**</code> i <strong>tak</strong></p>");
test("kod z odwróconym apostrofem", "``a ` b``", "<p><code>a ` b</code></p>");
test("niezamknięty kod", "tekst `kod bez końca", "<p>tekst `kod bez końca</p>");
test("ucieczka", "\\*nie kursywa\\* i 5 \\> 3", "<p>*nie kursywa* i 5 &gt; 3</p>");
test("nowa linia w akapicie", "pierwsza\ndruga", "<p>pierwsza<br>druga</p>");
test("link", "zobacz [stronę](https://example.com/a_b) tutaj",
  '<p>zobacz <a href="https://example.com/a_b">stronę</a> tutaj</p>');
test("link z pogrubieniem", "[**x**](https://example.com)", '<p><a href="https://example.com"><strong>x</strong></a></p>');
test("link z nawiasem", "[w](https://pl.wikipedia.org/wiki/A_(b))", '<p><a href="https://pl.wikipedia.org/wiki/A_(b)">w</a></p>');
test("goły adres", "Zobacz https://example.com/x?a=1. Koniec", '<p>Zobacz <a href="https://example.com/x?a=1">https://example.com/x?a=1</a>. Koniec</p>');
test("adres w nawiasach ostrych", "<https://example.com>", '<p><a href="https://example.com">https://example.com</a></p>');
test("obraz nie jest wczytywany", "![wykres](https://example.com/w.png)",
  '<p><a href="https://example.com/w.png">obraz: wykres</a></p>');
test("wzór bez zmian", "Wzór \\( a_1 * b_2 * c \\) i $$x_i*y_i$$.",
  '<p>Wzór <span class="wzor">\\( a_1 * b_2 * c \\)</span> i <span class="wzor">$$x_i*y_i$$</span>.</p>');

// --- security ---
test("HTML jako tekst", "<script>alert(1)</script> <b>x</b>", "<p>&lt;script&gt;alert(1)&lt;/script&gt; &lt;b&gt;x&lt;/b&gt;</p>");
test("img onerror jako tekst", '<img src=x onerror="alert(1)">', '<p>&lt;img src=x onerror="alert(1)"&gt;</p>');
test("link javascript: nie jest linkiem", "[klik](javascript:alert(1))", "<p>[klik](javascript:alert(1))</p>");
test("link data: nie jest linkiem", "[klik](data:text/html,x)", "<p>[klik](data:text/html,x)</p>");
test("link względny nie jest linkiem", "[klik](/api/zamknij)", "<p>[klik](/api/zamknij)</p>");
test("javascript: w nawiasach ostrych", "<javascript:alert(1)>", "<p>&lt;javascript:alert(1)&gt;</p>");

// --- blocks ---
test("nagłówki", "# Jeden\n## Dwa\n###### Sześć", "<h3>Jeden</h3><h4>Dwa</h4><h6>Sześć</h6>");
test("znacznik bez spacji to nie nagłówek", "#temat", "<p>#temat</p>");
test("nagłówek z formatowaniem", "## **Wynik** `x`", "<h4><strong>Wynik</strong> <code>x</code></h4>");
test("akapity", "raz\n\ndwa", "<p>raz</p><p>dwa</p>");
test("linia pozioma", "a\n\n---\n\nb", "<p>a</p><hr><p>b</p>");
test("lista punktowana", "- raz\n- dwa\n* trzy", "<ul><li>raz</li><li>dwa</li><li>trzy</li></ul>");
test("lista numerowana", "1. raz\n2. dwa", "<ol><li>raz</li><li>dwa</li></ol>");
test("lista numerowana od 3", "3. trzy\n4. cztery", '<ol start="3"><li>trzy</li><li>cztery</li></ol>');
test("lista po akapicie bez pustej linii", "Kroki:\n1. raz\n2. dwa", "<p>Kroki:</p><ol><li>raz</li><li>dwa</li></ol>");
test("liczba w środku akapitu nie zaczyna listy", "Było to w\n1986. roku", "<p>Było to w<br>1986. roku</p>");
test("lista zagnieżdżona", "- a\n  - b\n  - c\n- d", "<ul><li>a<ul><li>b</li><li>c</li></ul></li><li>d</li></ul>");
test("lista zagnieżdżona w numerowanej", "1. a\n   - b\n2. c", "<ol><li>a<ul><li>b</li></ul></li><li>c</li></ol>");
test("lista z pogrubieniem", "- **Nazwa**: opis", "<ul><li><strong>Nazwa</strong>: opis</li></ul>");
test("lista luźna", "1. raz\n\n2. dwa", "<ol><li><p>raz</p></li><li><p>dwa</p></li></ol>");
test("dalszy ciąg punktu", "- pierwsza linia\n  druga linia", "<ul><li>pierwsza linia<br>druga linia</li></ul>");
test("lista zadań", "- [ ] zrobić\n- [x] zrobione", '<ul><li class="zadanie">☐ zrobić</li><li class="zadanie">☑ zrobione</li></ul>');
test("różne rodzaje list obok siebie", "1. a\n- b", "<ol><li>a</li></ol><ul><li>b</li></ul>");
test("cytat", "> mądre słowa\n> dalej\n\npo", "<blockquote><p>mądre słowa<br>dalej</p></blockquote><p>po</p>");
test("cytat z listą", "> - a\n> - b", "<blockquote><ul><li>a</li><li>b</li></ul></blockquote>");
test("blok kodu", "```python\nprint('**x**')\n```\npo",
  '<div class="blok-kodu"><div class="naglowek-kodu"><span>python</span><button>Kopiuj</button></div>' +
  "<pre><code>print('**x**')</code></pre></div><p>po</p>");
test("blok kodu bez języka i bez zamknięcia (w trakcie pisania)", "```\n<b>a</b>\n  wcięte",
  '<div class="blok-kodu"><div class="naglowek-kodu"><span>kod</span><button>Kopiuj</button></div>' +
  "<pre><code>&lt;b&gt;a&lt;/b&gt;\n  wcięte</code></pre></div>");
test("blok kodu z tyldami i płotem w środku", "~~~\n```\nx\n~~~",
  '<div class="blok-kodu"><div class="naglowek-kodu"><span>kod</span><button>Kopiuj</button></div><pre><code>```\nx</code></pre></div>');
test("blok kodu w punkcie listy", "1. Krok:\n   ```sh\n   ls -la\n   ```\n2. Dalej",
  '<ol><li>Krok:<div class="blok-kodu"><div class="naglowek-kodu"><span>sh</span><button>Kopiuj</button></div>' +
  "<pre><code>ls -la</code></pre></div></li><li>Dalej</li></ol>");
test("tabela", "| Nazwa | Liczba |\n|:--|--:|\n| a | **1** |\n| b | 2 |",
  '<div class="tabela"><table><thead><tr><th class="do-left">Nazwa</th><th class="do-right">Liczba</th></tr></thead>' +
  '<tbody><tr><td class="do-left">a</td><td class="do-right"><strong>1</strong></td></tr>' +
  '<tr><td class="do-left">b</td><td class="do-right">2</td></tr></tbody></table></div>');
test("tabela bez kresek po bokach", "a | b\n--|--\n1 | 2",
  '<div class="tabela"><table><thead><tr><th>a</th><th>b</th></tr></thead><tbody><tr><td>1</td><td>2</td></tr></tbody></table></div>');
test("kreska w zdaniu to nie tabela", "a | b\nc | d", "<p>a | b<br>c | d</p>");
test("pusty tekst", "", "");
test("końce linii Windows", "a\r\n\r\n- b\r\n- c", "<p>a</p><ul><li>b</li><li>c</li></ul>");

// --- robustness ---
liczba += 1;
const duzo = "*a ".repeat(20000) + "_b ".repeat(20000) + "[".repeat(5000) + "`".repeat(999) + "\n> ".repeat(300) + "\n" +
  Array.from({ length: 200 }, (_, i) => " ".repeat(i * 2) + "- x").join("\n");
const start = Date.now();
Markdown.drzewo(duzo);
assert.ok(Date.now() - start < 5000, "złośliwie długi tekst nie blokuje strony");

console.log(`markdown: ${liczba} testów OK`);
