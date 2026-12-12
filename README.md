# LocalMost

A simple browser app for chatting and writing with a language model running on your own
computer. The model is run by [llama.cpp](https://github.com/ggml-org/llama.cpp) (the `llama-server` program),
and LocalMost provides a chat window for it, a list of saved conversations and model settings.

The application's interface is in Polish; labels quoted below are given as they appear in the app,
with an English translation in parentheses.

## What stays on your computer

- LocalMost and `llama-server` accept connections only from this computer (address 127.0.0.1).
- The page does not download anything from the internet: the browser is told not to load resources
  from outside the application (the Content-Security-Policy header).
- The application uses only the Python standard library, with no additional packages.
- Conversations are saved as JSON files in the `rozmowy/` directory, settings in `ustawienia.json`
  and `ustawienia_modeli.json`, and logs in `logi/` (`localmost.log` and `llama-server.log`).
  Everything is kept in the application directory (unless you choose a different conversations directory).
- `llama-server` is started with a more detailed log level (`-lv 4`), because only then does its log say how many
  of the model's layers went to the graphics card. With llama.cpp `b13044` this log does not contain the text of
  conversations. The log is overwritten every time a model is loaded.

The internet is needed only to download the application, llama.cpp and model files.

## Requirements

- Windows, Linux or macOS.
- Python 3.10 or newer.
- llama.cpp (the `llama-server` program).
- A model in GGUF format.

## Installation on Windows

1. **Python.** Install Python from https://www.python.org/downloads/ and in the installer select
   adding Python to the PATH variable. To check, in PowerShell: `python --version`. If Windows does not
   recognize the `python` command, use `py` (the installer adds it separately): `py --version`, `py uruchom.py`.
2. **llama.cpp.** Packages for Windows are on https://github.com/ggml-org/llama.cpp/releases
   in releases named with the letter "b" and a number (e.g. `b13044`), in the **Assets** section; the release marked
   "Latest" may not have them. Unpack the package into a separate folder, e.g. `C:\llama`, so that
   `llama-server.exe` sits directly in that folder:
   - NVIDIA card: two packages with the same CUDA version, e.g. `llama-b13044-bin-win-cuda-12.4-x64.zip`
     and `cudart-llama-bin-win-cuda-12.4-x64.zip`. Three files from the second package (`cublas64_12.dll`,
     `cublasLt64_12.dll`, `cudart64_12.dll`) must be in the same folder as `llama-server.exe`,
     not in a subfolder: without them llama-server does not see the card and the whole model runs on the CPU.
     To check, in PowerShell: `C:\llama\llama-server.exe --list-devices` shows the card as `CUDA0`.
     The CUDA version in the package name must not be higher than "CUDA Version" in the output of
     `nvidia-smi`; if it is, update the graphics driver or choose a package with an older CUDA version;
   - AMD or Intel card: `llama-…-bin-win-vulkan-x64.zip`;
   - no graphics card: `llama-…-bin-win-cpu-x64.zip`.
3. **LocalMost.** Install Git for Windows (https://git-scm.com/install/windows), then
   in PowerShell clone the repository into `C:\LocalMost`, using the repository address from the **Code** button:
   ```
   cd C:\
   git clone REPOSITORY-ADDRESS LocalMost
   ```
   An application downloaded this way is updated with a double-click (see "Updating"). You can also download a ZIP
   (Code button → Download ZIP) and unpack it, but then every new version has to be downloaded manually.
4. **First run.** Double-click the `Uruchom LocalMost.pyw` file. The application will create the
   `ustawienia.json` file and open the browser. If it does not yet know the path to `llama-server`, it shows
   a message on the page.
5. **Settings.** Close the application with the **Zamknij aplikację** (Close application) button on the page, open
   `ustawienia.json` in Notepad and enter the paths. In JSON write `/` or `\\` instead of `\`:
   ```json
   {
     "llama_server": "C:/llama/llama-server.exe",
     "katalog_modeli": "C:/Users/You/.lmstudio/models",
     "katalog_rozmow": "rozmowy",
     "port": 8765,
     "port_modelu": 8766
   }
   ```
   Then start the application again with a double-click. The models folder can also be changed later on the
   page, without editing the file (see [Models](#models)).

On Linux and macOS start it with `python3 uruchom.py`.

## Running

- **Double-click `Uruchom LocalMost.pyw`**: the application runs in the background, without a console window, and opens
  the browser. Double-clicking again while the application is already running only opens it in the browser.
  You can create a desktop shortcut to this file. `.pyw` files are run by the `pythonw.exe` program
  from the Python installation folder; if a double-click opens the file in another program, set `.pyw`
  files to open with that program.
- **`python uruchom.py`** in PowerShell: the same, but with a console window that shows messages.
  Useful when something does not work.

## The window

- **Left panel**: **Nowa rozmowa** (New conversation), the list of saved conversations (the bin icon that appears on
  a conversation deletes it), and at the bottom the link to the manual and the **Zamknij aplikację** (Close
  application) button.
- **Top bar**: the name of the selected model. Clicking it opens the list of models with a search field; the model
  that is loaded is marked there. Next to the name is the model's state (*Niezaładowany*, *Ładowanie…*, *Gotowy*,
  *Błąd ładowania*: not loaded, loading, ready, load error) and, when the selected model is not the loaded one,
  the **Załaduj** (Load) button. The **Ustawienia** (Settings) button shows and hides the right panel.
- **Middle**: the conversation and the message field. Enter sends, Shift+Enter starts a new line. While the model
  writes, the send button turns into a stop button. Under the field a bar shows how much of the model's context
  the conversation takes.
- **Right panel**: the settings, in sections that fold: loading the model, the response, the system instruction
  and the appearance of the application.

Both side panels change width when you drag their inner edge (or focus the edge and press the left and right arrow
keys); a double click restores the default width. The widths and whether the settings panel is shown are remembered
in the browser.

**Help.** Every setting has a small question mark. Pointing at it shows in one sentence what the setting does;
clicking it opens the manual in a separate tab, at that setting. The manual is a part of the application (the address
`/instrukcja`), it describes every setting with its default value, and it has a table of contents, a **Wróć do
aplikacji** (Back to the application) button and a **Na górę** (To the top) button.

**Appearance.** The **Wygląd aplikacji** (Appearance) section of the settings changes the theme (as the system,
light, dark), the colour of the main buttons (neutral, six ready colours or your own), the size of the conversation
text and the width of the conversation. The changes work at once and are remembered in the browser (its local
storage for this address), not in the application's files, so another browser on the same computer starts with the
default look. **Przywróć wygląd domyślny** restores the defaults.

## Models

Models in GGUF format are published on https://huggingface.co (search for the model name
with `GGUF` added, e.g. `Qwen3 8B GGUF`). Download the chosen `.gguf` file into the models directory; LocalMost
searches it together with its subdirectories, so the LM Studio models directory works too (LM Studio shows
its location in the tab with downloaded models). A new file appears on the list after the page is
refreshed.

**Changing the models folder.** Click the model's name in the top bar. At the bottom of the list is the current
models folder; click **Zmień folder** (Change folder), enter the full path of the folder (e.g. `D:\Modele`; here a
single `\` is fine) and click **Zapisz** (Save) or press Enter. The folder must exist. The
list of models is read again at once and the path is saved in `ustawienia.json`. A loaded model that is not in the new
folder is unloaded.

**Moving models to another disk.** Move the whole models folder with its subfolders unchanged, then point
the models folder to the new location, as described above. Settings are remembered under the model's path inside the models folder
(e.g. `author/repository/file.gguf`), so they stay with the model as long as that inner path is the same.

`mmproj…` files (image add-ons) are skipped, as are the further parts of models split into several files
(`…-00002-of-00003.gguf`); such a model is selected through its first part.

## Model responses

**Formatting.** Models write in Markdown: `**bold**`, lists, headings, tables, code blocks.
LocalMost shows this as formatted text. A code block has its own **Kopiuj** (Copy) button, and the
**Kopiuj** button under a response copies its source text, including the formatting characters. Your messages
and the model's reasoning are shown unchanged.

- HTML tags in responses are not executed, only shown as text.
- Images are not loaded: a link is shown instead of the image.
- Links work only for `http`, `https` and `mailto` addresses and open in a new tab.
  Clicking a link opens a page on the internet; the application itself still sends nothing.
- Math formulas (LaTeX) are shown as the model wrote them, without rendering.

**Statistics.** Under each model response there is a row of numbers; a description of each appears on
mouse hover:

- *tok/s*: writing speed in tokens per second (a token is a piece of a word);
- *tok.*: length of the response, including reasoning;
- *pierwszy token po* (first token after): how long the model read the conversation before it started writing;
- *kontekst* (context): how much of the conversation memory is used and how much is left. Below 10% the number turns red;
  then increase *Długość kontekstu* (Context length) or start a new conversation;
- *koniec* (end): why the model stopped writing: it finished the response itself (EOS, the end marker),
  hit a stop text, reached *Maks. długość* (Max length), ran out of context, or the response was
  stopped with the button.

Statistics are saved together with the conversation. Conversations from earlier versions do not have them.

The bar under the message field shows the same context numbers for the whole conversation, taken from its last
response, so they are visible without scrolling and after returning to a saved conversation. It appears after the
first response and turns red below 10%.

**Files from a response.** Every finished code block has the **Zapisz jako plik** (Save as file) button. The browser
saves the block's content to its downloads folder as `odpowiedz` with an extension taken from the language of the
block (`odpowiedz.html`, `odpowiedz.py`; `odpowiedz.txt` when the language is not given). The model itself does not
write anything to the disk; a file appears only when you click.

A block with an HTML page or an SVG drawing also has the **Podgląd** (Preview) button, which shows the page right
under the block's header. The page comes from the model, so it is treated as untrusted:

- it runs in a sandboxed frame with an origin of its own, so it cannot read the application's conversations or
  settings, call its API or use the browser's storage;
- it cannot connect to anything: only the scripts, styles and images written inside the page itself work, and
  resources from the internet (fonts, libraries from a CDN, images) are not loaded;
- it cannot open windows or replace the application's tab; a page that tries to go to another address goes blank.

A page that needs the internet can be saved as a file and opened in the browser, where these limits no longer
apply. Previews are kept only in the application's memory (the eight most recent) and disappear when it closes.

## Settings

The settings are in the right panel. The same descriptions, with default values, are in the manual built into the
application (the question mark next to each setting).

**Load settings** are remembered separately for each model. A change takes effect after clicking
**Załaduj** (Load), because the model is then loaded again.

- *Warstwy na karcie graficznej* (Layers on the graphics card): `auto` (chosen by llama.cpp), `all` or a number of layers. More layers
  on the card means faster responses and more graphics card memory used.
- *Długość kontekstu* (Context length): how much text (the conversation together with the response) the model sees at once; `0` means the value
  stored in the model file. A longer context uses more memory.
- *Wątki procesora* (CPU threads): `-1` means automatic.
- *Flash attention*: faster computation with lower memory use; `auto`, on or off.
- *Typ pamięci kontekstu K i V* (K and V context memory type): `f16` is full quality; `q8_0` and lower reduce context memory
  at the cost of quality.

Under **Więcej ustawień ładowania** (More load settings):

- *Rozmiar paczki (batch)* (Batch size): how many pieces of text the model processes at once when reading a message
  (default 2048). A smaller value uses less memory, but reads long messages more slowly.
- *Sposób wczytania pliku* (File loading method): `automatycznie` (automatic; usually file mapping), file mapping (`mmap`),
  plain loading without mapping, keeping in RAM (`mlock`, the system does not move the model to disk)
  or mapping and keeping in RAM.
- *Warstwy MoE na procesorze* (MoE layers on the CPU): only for MoE models (Mixture of Experts, e.g. with "A3B" in the name). The expert
  weights from that many first layers stay in RAM and are computed by the CPU, while the rest of the model goes to the card.
  This allows running a model larger than the card's memory. `0` turns it off.
- *Przesuwanie kontekstu po zapełnieniu* (Context shift when full): when the conversation fills the whole context, the oldest part is
  skipped and the model keeps writing. Off: the response ends at the end of the context.
- *Limit rozumowania (tokeny)* (Reasoning limit, tokens): for models that think before responding. The most tokens the
  model may spend on thinking in one response; after that it has to move on to the answer. `-1` means no limit, `0` means
  no thinking. Passed to `llama-server` as `--reasoning-budget`.
- *Pamięć kontekstu na karcie graficznej* (Context memory on the graphics card): on by default. Off: the memory of the
  conversation (the KV cache) stays in RAM, so a long context does not take the card's memory away from the model's
  layers; reading long conversations may be slower. Passed to `llama-server` as `--no-kv-offload`.
- *RoPE: częstotliwość bazowa i skala* (RoPE: base frequency and scale): for advanced users, for extending the context beyond the one the
  model was trained with; `0` means the value from the model file.

After loading, when only a part of the model went to the graphics card, a note under the model's status says how many
layers are on the card (e.g. "5 z 31", 5 of 31). The rest is computed by the CPU, which is much slower. With
*Warstwy na karcie graficznej* set to `auto`, llama.cpp moves layers to the CPU when the model together with the context does
not fit in the card's memory, so a shorter context or a smaller context memory type (`q8_0`) leaves room for more layers.

**Response settings** are separate for each model, are saved immediately after a change and take effect from the
next message. A field's value comes from one of three places, from the most important:

1. Your change (the label "zmienione" (changed) next to the field);
2. the value recommended by the model's author, stored in the model file (the label "od autora" (from the author)); not every model
   has it;
3. the LocalMost default value (no label). Exception: when the author stored recommendations in the model file, but without
   a repetition penalty, the penalty is off (`1`), because such authors usually assume it is off.

An empty field removes your change to that field, and the **Przywróć zalecane** (Restore recommended) button removes all your changes
for the selected model.

- *Rozumowanie* (Reasoning): only for models that think before responding (e.g. Qwen3), if the chat template
  in the model file allows it; for other models the field is not shown. *Jak ustawia model* (As set by the model) changes nothing
  (in parentheses, the level the model chooses itself). A lower level, e.g. `low`, means shorter thinking and a faster
  response; the highest level makes the model check many possibilities, so it can list
  examples endlessly. *Wyłączone* (Off) means a response without thinking. The list of levels comes from the model file.
- *Temperatura* (Temperature): randomness of responses; lower means more predictable responses.
- *Maks. długość* (Max length): the maximum number of pieces of text (tokens) in one response; `-1` means no limit.
- *Top K, Top P, Min P*: limit how many of the most probable words the model chooses from.
- *Kara za powtórzenia* (Repetition penalty): `1` turns it off; higher values make the model repeat words from the most recent
  part of the text less often (default `1.1`). High values, e.g. `1.4`, also penalize commas and common words,
  which breaks the text.
- *Zakres kary* (Penalty range): how many recent tokens the repetition penalty checks (`-1` the whole context). With the
  default `64` the penalty does not see a repeated longer line or paragraph.
- *Kara za obecność* (Presence penalty): `0` turns it off; lowers the chance of every word that has already appeared in the response, regardless
  of how long ago. Some authors recommend it against looping (e.g. Qwen: up to `1.5`); a high value
  can mix languages.
- *Seed*: `-1` random; the same value gives repeatable responses.

Under **Więcej ustawień odpowiedzi** (More response settings) are the less common sampling methods of llama.cpp. Each of
them is sent to `llama-server` only after you change it, so untouched fields leave its own behaviour as it is.

- *Kara za częstość* (Frequency penalty): `0` turns it off; lowers the chance of a word the more often it has already appeared.
- *DRY* (Don't Repeat Yourself): a penalty for repeating whole passages that have already appeared, not single words.
  *Mnożnik* (multiplier): `0` turns DRY off, a commonly used value is `0.8`. *Podstawa* (base): how fast the penalty
  grows with the length of the repeated passage. *Dozwolona długość* (allowed length): repetitions up to this many tokens
  are not penalized. *Zakres* (range): how many recent tokens are checked (`-1` the whole context).
- *Mirostat*: a different way of choosing words that keeps the "surprise" of the text at a constant level. Off, version 1
  or version 2; when it is on, Top K, Top P and Min P are not used. *Tau*: the target level (lower means more
  predictable text). *Eta*: how fast it corrects.
- *Typical P*: keeps the words whose probability is typical for the given place; `1` turns it off.
- *Top N sigma*: keeps the words within that many standard deviations of the best one; `-1` turns it off.
- *Dynamiczna temperatura* (Dynamic temperature): the temperature changes within the given range around the set value,
  depending on how sure the model is; range `0` turns it off. *Wykładnik* (exponent) shapes that dependence.
- *Kolejność etapów losowania* (Sampler order): the names of the stages separated with semicolons. Empty means the
  `llama-server` order: `penalties;dry;top_n_sigma;top_k;typ_p;top_p;min_p;xtc;temperature`. A stage left out of the
  list does not run.
- *XTC*: with the given probability discards the most obvious words above the threshold, so that the text is less
  formulaic; `0` turns it off.
- *Teksty zatrzymania* (Stop texts): one per line; when the model writes such a text, the response ends.

**Instrukcja systemowa** (System instruction) is a fixed instruction for the model. It is saved in the current conversation and is
remembered: every new conversation starts with the most recently entered instruction. Old conversations keep
their own.

When the model fails to load (e.g. too many layers or too long a context for the card's memory), the settings panel
opens and the end of the `llama-server` log with the cause appears under the model's status.

## Updating

Close LocalMost and double-click `Aktualizuj.pyw`. A window opens that downloads the new
version from GitHub (`git pull`) and shows which version it was updated from and to; the changes are described in
`CHANGELOG.md`. `Aktualizuj.pyw` runs the same Python as `Uruchom LocalMost.pyw`, so Python
does not have to be in the PATH variable. `Aktualizuj.bat` does the same, but requires the `py` or `python` command.
This is the only action of the application that connects to the internet, and it happens only after a
double-click.

Conversations, settings and logs are not part of the repository (they are in `.gitignore`), so updating
does not change them. Do not delete the application folder: your data is in it.

**Moving from a version downloaded as a ZIP.** Clone the application with `git clone` into a new folder
(e.g. `C:\LocalMost-git`), move `rozmowy\`, `ustawienia.json`
and `ustawienia_modeli.json` into it from the old folder, and then use the new folder (you can keep the old one as a copy).

## Closing

The **Zamknij aplikację** (Close application) button at the bottom of the left panel (or Ctrl+C in the console window, if the application
runs through `python uruchom.py`). The model is then unloaded from memory.

Closing the browser tab alone does not close the application: it keeps running in the background, and the loaded model
occupies graphics card memory. Return to it by double-clicking `Uruchom LocalMost.pyw` and close it
with the button.

## Troubleshooting

- *"Port … jest zajęty"* (Port … is in use): another program is running on this port, e.g. a `llama-server`
  started manually earlier. Close it or change `port_modelu` in `ustawienia.json`.
- *The application does not start because the port is in use*: LocalMost is already running in another window or the port is used by
  another program; change `port` in `ustawienia.json`.
- *Empty model list*: click the model's name in the top bar and check the models folder shown at the bottom of
  the list.
- *The graphics card's memory is full, but the CPU does the work and responses are slow*: a part of the model is in RAM.
  The note under the model's status says how many layers are on the card. Set a shorter *Długość kontekstu* (Context length),
  choose `q8_0` as the context memory type or turn off *Pamięć kontekstu na karcie graficznej*, then click **Załaduj** (Load).
- *The model loads into RAM instead of the card*: `llama-server.exe --list-devices` does not show the card.
  Most often the three files from the `cudart` package are missing from the `llama-server.exe` folder (installation step 2).
- *The model writes the same thing over and over or lists things endlessly*: click **Przywróć zalecane** (Restore recommended) to return to the
  model author's settings, and check the recommended temperature, Top K,
  Top P and Min P on the model's page (Hugging Face). For a model that thinks before responding, set a lower *Rozumowanie* (Reasoning) level, e.g. `low`.
  If that is not enough, set *Kara za obecność* (Presence penalty), e.g. `1.0`–`1.5`. Do not raise the repetition penalty
  above about `1.15`: a high penalty breaks the text, and it does not see longer repetitions anyway.
- *"python is not recognized…" ("nie rozpoznano…")*: Python is not in the PATH variable. Instead of `python`
  type `py`, e.g. `py uruchom.py`, or reinstall Python with adding to PATH selected.
  For updating use `Aktualizuj.pyw`, which does not need PATH.
- *Nothing happens after a double-click*: the application's messages are in `logi/localmost.log`; a startup error
  is also shown in a small window. Run `python uruchom.py` in PowerShell to see the messages
  as they appear.

## Tests

```
python -m unittest discover -s tests
```

The test with a real `llama-server` runs after setting the variables `LLAMA_SERVER` (path to the
program) and `TEST_MODEL` (a small `.gguf` file). The response formatting tests (`tests/markdown_test.js`)
require the `node` program; without it they are skipped. The application itself does not need it.
