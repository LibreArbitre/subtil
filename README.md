# Subtil

**English** · [Français](README.fr.md)

Subtil writes French and English subtitles for films that have none, from the `.mkv` files of a private library, mainly in languages for which no subtitles can be found (Danish or Thai films, for example). Speech recognition runs on your own NVIDIA card; only the dialogue text goes to a translation model, and only if you allow it.

![Review screen: Japanese original, English and French translations side by side, with the lines worth a second look marked in colour](docs/images/relecture.png)

<sub>The review screen, on a demo film made up for these screenshots. The interface is in French for now.</sub>

## What Subtil adds to Whisper

Whisper gives a transcript. Subtil turns it into subtitles you can watch: lines short enough to read, timed on speech and shot changes, translated with the whole film in mind. It works film by film or through a whole folder, then points you to the few percent of lines worth checking by hand.

What comes out, next to each film:

- `Film.<original language>.srt`, a transcript of the original track;
- `Film.fr.srt` and `Film.en.srt`, translated from the original, never French from English;
- optionally `Film.fr.bilingue.ass`, original at the top of the screen and translation at the bottom, which Kodi, VLC and mpv play like any other subtitle file.

On a recent high-end card, a two-hour Danish film takes about 50 minutes end to end, plus $0.25 of translation for both languages.

## How it works

```mermaid
flowchart LR
    A[".mkv"] --> B["Original audio track<br/>(never a dub)"]
    B --> C["Voice separation<br/>MelBand RoFormer"]
    C --> D["Speech recognition<br/>Qwen3-ASR or Whisper large-v3"]
    D --> E["Cue splitting<br/>aligned to shot changes"]
    E --> F["Film brief<br/>characters, register, glossary"]
    F --> G["Translation<br/>+ condensation"]
    G --> H[".srt files"]
    classDef cloud fill:#fff4d6,stroke:#c9a227,color:#222
    class F,G cloud
```

Everything runs locally except the two highlighted steps, which call a text model of your choice (OpenRouter, Ollama Cloud, or Ollama on your own machine).

Qwen3-ASR and its forced aligner handle the eleven languages they cover (Chinese, English, Cantonese, French, German, Italian, Japanese, Korean, Portuguese, Russian, Spanish); Whisper large-v3, through Faster-Whisper-XXL, handles every other language Whisper knows. The film brief is written once from the whole transcript (characters, who says *tu* or *vous* to whom, recurring names, likely mishearings, songs) and goes with every translated batch.

Some things the diagram does not show:

- Text Whisper tends to invent is removed: fake credits ("Subtitles by…" in a dozen languages), hesitations, words looping over a silence, stray words in another writing system.
- Translated lines too fast to read are rewritten shorter and measured again, down to 17 characters per second in French and 20 in English.
- Scripts written without spaces (Chinese, Japanese, Thai, Lao, Burmese, Khmer) and right-to-left scripts (Arabic, Hebrew, Persian) have their own rules for splitting, line width and review.

## The interface

`subtil ui` opens a local web page with four tabs.

![Film tab: audio tracks of a film, with the original-language track suggested and the French dub left aside](docs/images/film.png)

**Film.** Paste a path or browse to a film. Subtil suggests the original-language track (here the Japanese one, not the French dub), estimates time and cost, and asks what may leave the machine.

![Folder tab: plan for a folder of films, showing which ones already have subtitles and which audio track will be used for the others](docs/images/dossier.png)

**Folder.** "Voir le plan" (show the plan) lists what would happen to each film without computing anything: already subtitled, to do (with the track it will use), or set aside when the original language is uncertain. "Lancer le lot" (start the batch) then works through the folder one film at a time.

**Tasks** shows the live log of each job. **Review** (first screenshot) puts the original and the translations side by side. "Seulement ce qui est à revoir" (only what needs checking) keeps only uncertain transcription, names the brief thinks were misheard, and translations that are too fast or too long. Click a line to fix it; the `.srt` is updated at once, every change can be undone, and fixes survive if the film is processed again.

## What leaves your machine

| | Sent | When |
|---|---|---|
| Audio and video | never | |
| Dialogue text | to the translation service set in `[translate]` | only if you tick the box (or pass `--allow-cloud-text`) |
| Key frames, 3 per scene, downscaled | to the same service, to describe scenes | only if you tick that separate box (`--allow-cloud-images`) |

Without a translation key, Subtil still produces the original-language subtitles. Pointed at a local Ollama, nothing leaves the machine at all.

## Requirements

- Windows 10 or 11, LTSC editions included.
- An NVIDIA card with 12 GB of memory (RTX 3060 or better) and a recent driver from nvidia.com.
- About 20 GB of free disk space.
- For translation, a key for an OpenAI-compatible API. On the evaluation corpus, Claude Haiku 5.5 through OpenRouter gave the best quality for its price.
- No Microsoft account, Microsoft Store or winget.

## Installation

1. Download the repository (**Code › Download ZIP**) and unzip it, preferably in a folder without accents in its path (for example `C:\subtil\app`).
2. Double-click `installer.cmd`. It downloads uv, FFmpeg and Faster-Whisper-XXL from their official GitHub pages, at pinned versions checked against their SHA-256, then Python, PyTorch and the libraries. Allow 20 to 40 minutes. Everything goes into `C:\subtil`; nothing is added to Windows settings.
3. Double-click `Subtil.cmd`: the browser opens on the interface. The first film downloads the models (several GB).

[LISEZ-MOI.txt](LISEZ-MOI.txt) is the user guide shipped in the download, in French.

### GPU in another machine

If your everyday PC has no NVIDIA card but another machine on your network does (a virtual machine with GPU passthrough, for example), install Subtil there and run `Subtil-reseau.cmd` (or `subtil ui --reseau`). Open the address it prints from any PC on the network and enter the password chosen at first launch.

- Only non-public addresses get in (private ranges, link-local, Tailscale's CGNAT range), and all of them need the password.
- Paths copied on another PC (`\\nas\films\Film.mkv`, `Z:\Film.mkv`) are translated through `[interface.paths]`; on Linux, mounted SMB shares are recognised without any setting.
- Authentication is plain HTTP Basic: keep it to your home network.

### Manual install

With a recent NVIDIA driver, [uv](https://github.com/astral-sh/uv/releases) and [FFmpeg](https://github.com/GyanD/codexffmpeg/releases) on the PATH:

```powershell
uv sync --extra gpu
copy config.example.toml subtil.toml
uv run subtil doctor
```

uv installs Python 3.12 and PyTorch (CUDA 13) itself; the CUDA Toolkit is not needed. Some C libraries used by the Qwen aligner cannot read files under a path with accents (`C:\Users\Hélène\...`): in that case set `$env:UV_PROJECT_ENVIRONMENT = "C:\subtil\venv"` before `uv sync` and keep it for `uv run`. `subtil doctor` flags the problem.

## Command line

```powershell
uv run subtil ui                                    # web interface (127.0.0.1:8765)
uv run subtil ui --reseau                           # open to the local network, with a password
uv run subtil probe "Film.mkv"                      # list audio tracks
uv run subtil run "Film.mkv"                        # Film.<original language>.srt next to the film
uv run subtil run "Film.mkv" --track 1 --language it --to fr --to en --allow-cloud-text
uv run subtil translate-srt "Film.it.srt" --from it --to fr   # translate an existing SRT
uv run subtil batch "D:\Films" --to fr --to en --dry-run      # what a batch would do, nothing computed
uv run subtil batch "D:\Films" --to fr --to en --allow-cloud-text --recursive
uv run subtil eval --label test                     # measure on your own corpus (see eval/corpus.example.toml)
```

Every step is cached in the work folder: running a film again only redoes what is missing (`--force` redoes everything). In a batch, a track without a language tag is identified by Whisper on three 20-second samples, two of which must agree; when in doubt the film is set aside with its track list, to be picked up with `subtil run --track N`.

## Configuration

`subtil.toml`, copied from the commented [config.example.toml](config.example.toml): engines, models, readability rules, folders, what may be sent, interface. API keys and the interface password only go in environment variables or a `.env` file, never in the TOML. There is no default translation model: choose one in `[translate] model`.

The design notes (pipeline, engines, readability rules, evaluation) are in [docs/CADRAGE.md](docs/CADRAGE.md), in French.

## Status

Test version. So far it has processed a complete Danish film and full episodes in Norwegian and Japanese, and English is measured on a corpus of 22 films. The rules for Thai, Arabic, Korean and the other non-Latin scripts are covered by tests but have not been tried on real audio yet. Speaker dashes (two characters in one subtitle) are experimental. The installer is Windows only for now.

## Private use

Subtil is meant for films you own a legal copy of. The subtitles it produces translate the dialogue of copyrighted works and are not meant to be shared. It only reads video files already on your machine and does not bypass any protection.

## License

MIT, see [LICENSE](LICENSE). The tools and models Subtil downloads keep their own licenses: Faster-Whisper-XXL, FFmpeg, uv, PyTorch, Qwen3-ASR, Whisper and the voice separation model are fetched from their official pages and never redistributed with Subtil.
