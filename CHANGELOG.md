# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning:
[Semantic Versioning](https://semver.org/).

## [0.7.0] - 2026-12-12

### Added
- A new look of the whole page: a list of conversations on the left, the conversation in the middle and a settings
  panel on the right that can be hidden. Both side panels can be resized by dragging their edge.
- Model selection in the top bar: a list with a search field, the size of each file and a mark on the loaded
  model. Next to it the state of the selected model and a **Załaduj** (Load) button.
- A question mark next to every setting: pointing at it shows one sentence about the setting, clicking it opens
  the manual at that setting.
- A manual built into the application (`/instrukcja`, opened in a separate tab): every setting with an
  explanation and its default value.
- **Wygląd aplikacji** (Appearance) in the settings: theme (system, light, dark), colour of the main buttons,
  size of the conversation text and width of the conversation. Remembered in the browser.
- A bar under the message field showing how much of the model's context the conversation takes, also after
  returning to a saved conversation.
- Formatting of model responses (Markdown): bold, italics, headings, lists, tables, quotes,
  links and code blocks with a copy button. HTML in responses is not executed, images are not
  loaded.
- **Zapisz jako plik** (Save as file) on every finished code block in a response: the browser saves the block as
  `odpowiedz.html`, `odpowiedz.py` and so on, with the extension taken from the block's language.
- **Podgląd** (Preview) on blocks with an HTML page or an SVG drawing: the page is shown under the block's header,
  with its own scripts and styles working, but cut off from the application and from the network.
- Statistics under a response: tokens per second, response length, time to first token, used
  and remaining context.
- The reason a response ended: the model finished by itself (EOS), length limit, end of context or
  stopped with the button.
- A clear message when the conversation does not fit in the model's context.
- The models folder can be changed on the page (**Zmień folder** at the bottom of the model list), without editing
  `ustawienia.json`.
- A note under the model's status when only a part of the model's layers went to the graphics card.
- New load settings: reasoning limit in tokens (`--reasoning-budget`) and keeping the context memory in RAM
  instead of on the graphics card (`--no-kv-offload`).
- New response settings: frequency penalty, DRY, Mirostat, Typical P, Top N sigma, dynamic temperature and
  sampler order.

### Changed
- Conversation files have a new field with response statistics. Versions 0.6.0 and older will open such a conversation,
  but will not add new messages to it.
- Once one of the new load or response settings is changed for a model, versions 0.6.0 and older do not read
  `ustawienia_modeli.json`: they set it aside as `ustawienia_modeli.json.uszkodzony` and start with default
  settings. Until then the file stays readable for them.
- Fields in `ustawienia_modeli.json` that the application does not know (from a newer version) are skipped
  instead of the file being treated as damaged.
- `llama-server` is started with the log level `-lv 4`, which is where it reports the number of layers on the card.
- The "Kopiuj" (Copy) button under a response copies the source text, including the formatting characters.
- Lists of choices, the list of models and scroll bars are drawn by the page instead of the system, and number
  fields no longer have the small arrows.
- The message field grows with the text, and the send button turns into a stop button while the model writes.
- When a model fails to load, the settings panel opens and shows the cause.
- The README, this changelog and the comments in the code are now in English. The application's
  interface stays in Polish.
- The default models folder (`modele/`) and `*.gguf` files are now ignored by git.

### Fixed
- A response setting changed right after switching to another model was saved for the previously selected model.

## [0.6.0] - 2026-12-07

### Added
- Updating with a double-click on `Aktualizuj.pyw`: it runs with the same Python as `Uruchom LocalMost.pyw`,
  so it does not require Python in the PATH variable or the `py` command.

## [0.5.1] - 2026-12-07

### Fixed
- `Aktualizuj.bat` also works when Python is not in the PATH variable: it first uses the `py`
  command, then `python`, and when neither is available, it says where to download Python.

## [0.5.0] - 2026-12-07

### Added
- The *Rozumowanie* (Reasoning) setting for models that think before responding: a reasoning level or
  turning reasoning off. The available levels come from the chat template in the model file.
- *Kara za obecność* (presence penalty) in the response settings.

### Changed
- When the model file contains the author's recommendations, but without a repetition penalty, the penalty is off (1.0)
  instead of the default 1.1.
- Description of how to fix looping in the README.

## [0.4.0] - 2026-12-07

### Added
- Response settings recommended by the model's author: read from the GGUF file (keys
  `general.sampling.*`), marked next to the field; your changes take precedence, the
  "Przywróć zalecane" (Restore recommended) button removes them.
- New load settings: batch size, file loading method (mmap, mlock), MoE layers
  on the CPU, context shift when full, RoPE (base frequency and scale).
- New response settings: repetition penalty range, XTC (probability and threshold), stop
  texts.
- The system instruction is remembered and entered into every new conversation.

### Changed
- Response settings are separate for each model. Previously changed shared response
  settings are carried over to the models that had saved load settings.
- Default repetition penalty: 1.1 instead of 1.0 (off), so that the model loops less often.
- llama.cpp installation instructions: where the Windows packages are and that the `cudart` files must be next to
  `llama-server.exe`.

## [0.3.0] - 2026-12-07

### Added
- Updating with a double-click on `Aktualizuj.bat` for an application downloaded with `git clone`: it checks
  that the application is closed, downloads the new version and shows the version number change; conversations
  and settings stay unchanged.

### Changed
- Installation instructions: downloading with `git clone` instead of a ZIP; description of moving from the ZIP version.

## [0.2.0] - 2026-12-07

### Added
- Starting with a double-click on `Uruchom LocalMost.pyw`, without a console window; double-clicking again while the
  application is running only opens it in the browser.
- The "Zamknij aplikację" (Close application) button: unloads the model and ends the program.
- Application log `logi/localmost.log`; a startup error without a console window is shown in a small window (Windows).

## [0.1.0] - 2026-12-07

### Added
- Chatting with the model in the browser with the response displayed as it is written, Zatrzymaj (Stop),
  Wygeneruj ponownie (Regenerate) and Kopiuj (Copy) buttons, and the model's reasoning in an expandable section, if the model provides it.
- Conversations saved as JSON files: list, opening, deleting; title from the first message.
- Choosing a GGUF model from the models directory (including subdirectories, as in LM Studio).
- Load settings separately for each model: layers on the graphics card, context length,
  threads, flash attention, context memory type.
- Response settings: temperature, maximum length, Top K, Top P, Min P, repetition penalty,
  seed; system instruction in every conversation.
- Starting and unloading `llama-server`, loading status and the cause of an error from its log.
- Servers only on 127.0.0.1, protection against requests from other sites, no loading of resources
  from outside.
