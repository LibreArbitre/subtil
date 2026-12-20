"""Point d'entrée `subtil`."""

import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Annotated, Optional

import typer

from subtil import config as config_module

app = typer.Typer(help="Sous-titres FR et EN pour des films en VO, en local.", no_args_is_help=True)

ConfigOption = Annotated[
    Optional[Path], typer.Option("--config", "-c", help="Fichier TOML (défaut : ./subtil.toml).")
]
VideoArgument = Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Fichier vidéo (.mkv).")]


@app.callback()
def main() -> None:
    pass


@app.command()
def doctor(config: ConfigOption = None) -> None:
    """Vérifie l'installation : Python, ffmpeg, ffprobe, PyTorch et GPU."""
    cfg = config_module.load(config)
    ok = True

    typer.echo(f"Python {platform.python_version()} ({sys.prefix})")
    if not sys.prefix.isascii():
        # nagisa (chargé par l'aligneur Qwen) et d'autres bibliothèques en C ne savent pas
        # ouvrir leurs fichiers sous Windows si le chemin contient un accent.
        typer.secho("L'environnement Python est dans un chemin non ASCII : le déplacer, "
                    "par exemple avec UV_PROJECT_ENVIRONMENT=C:\\subtil\\venv", fg="red")
        ok = False
    for tool in ("ffmpeg", "ffprobe"):
        path = shutil.which(tool)
        if path is None:
            typer.secho(f"{tool} : introuvable dans le PATH (relancer installer.cmd, ou lancer par Subtil.cmd)", fg="red")
            ok = False
            continue
        version = subprocess.run([path, "-version"], capture_output=True, text=True).stdout.splitlines()[0]
        typer.echo(f"{tool} : {version}")

    try:
        import torch
    except ImportError:
        typer.secho("PyTorch : absent (uv sync --extra gpu)", fg="red")
        ok = False
    else:
        if torch.cuda.is_available():
            typer.echo(f"GPU : {torch.cuda.get_device_name(0)}, PyTorch {torch.__version__}, CUDA {torch.version.cuda}")
        else:
            typer.secho(f"PyTorch {torch.__version__} : CUDA indisponible (pilote NVIDIA ?)", fg="red")
            ok = False

    typer.echo(f"Configuration : {cfg.source or 'valeurs par défaut'}")
    typer.echo(f"Dossier de travail : {cfg.work_dir}")
    typer.echo(f"Cache des modèles : {cfg.hf_home or 'défaut Hugging Face'}")

    stt = cfg.data.get("stt", {})
    typer.echo(f"Moteurs de transcription : {', '.join(stt.get('engines', ['qwen3-asr']))}")
    executable = stt.get("whisper-xxl", {}).get("executable")
    if "whisper-xxl" in stt.get("engines", []) or executable:
        if executable and Path(executable).exists():
            typer.echo(f"Faster-Whisper-XXL : {executable}")
        else:
            typer.secho(f"Faster-Whisper-XXL introuvable ({executable}) : les langues hors Qwen, la détection "
                        "de langue et les locuteurs ne marcheront pas (relancer installer.cmd)", fg="yellow")
    if cfg.separation_model:
        typer.echo(f"Séparation des voix : {cfg.separation_model} (modèles dans {cfg.separation_models})")

    translate = cfg.data.get("translate", {})
    if translate.get("model"):
        key = translate.get("api_key_env", "OPENROUTER_API_KEY")
        local = any(h in translate.get("base_url", "") for h in ("localhost", "127.0.0.1"))
        state = "pas de clé (local)" if local else ("clé présente" if os.environ.get(key) else f"{key} ABSENTE du .env")
        typer.echo(f"Traduction : {translate['model']} ({state})")
        if not local and not os.environ.get(key):
            typer.secho("  la traduction échouera tant que la clé n'est pas dans le fichier .env", fg="yellow")
    else:
        typer.secho("Traduction : aucun modèle choisi ([translate] model)", fg="yellow")
    if not ok:
        raise typer.Exit(1)


@app.command()
def probe(video: VideoArgument) -> None:
    """Liste les pistes audio d'une vidéo."""
    from subtil.estimate import clock
    from subtil.media.probe import probe as probe_media

    media = probe_media(video)
    typer.echo(f"Durée {clock(round(media.duration / 60))}, {media.fps or '?'} images/s")
    for t in media.audio_tracks:
        flags = " (par défaut)" if t.default else ""
        typer.echo(f"  --track {t.index} : {t.codec} {t.channel_layout or t.channels}, "
                   f"langue {t.language or '?'}, « {t.title or ''} », délai {t.start_time:.3f} s{flags}")


@app.command()
def run(
    video: VideoArgument,
    track: Annotated[Optional[int], typer.Option(help="Piste audio de la VO (voir `subtil probe`).")] = None,
    language: Annotated[Optional[str], typer.Option(help="Langue de la VO si l'étiquette du MKV manque ou ment.")] = None,
    output_dir: Annotated[Optional[Path], typer.Option(help="Dossier des .srt (défaut : à côté de la vidéo).")] = None,
    force: Annotated[bool, typer.Option(help="Refaire toutes les étapes.")] = False,
    separation: Annotated[bool, typer.Option(
        help="Isoler les voix de la musique et des effets avant la transcription.")] = True,
    to: Annotated[Optional[list[str]], typer.Option(
        "--to", help="Traduire aussi, depuis la VO : --to fr --to en.")] = None,
    context: Annotated[str, typer.Option(help="Titre, synopsis, personnages, pour la fiche du film.")] = "",
    allow_cloud_text: Annotated[bool, typer.Option(
        help="Autoriser l'envoi du texte des dialogues (jamais l'audio) au service de traduction.")] = False,
    condense: Annotated[bool, typer.Option(help="Raccourcir les traductions trop rapides à lire.")] = True,
    allow_cloud_images: Annotated[bool, typer.Option(
        help="Autoriser l'envoi d'images clés du film au modèle, pour décrire les scènes dans la fiche du film.")] = False,
    speakers: Annotated[Optional[bool], typer.Option(
        "--speakers/--no-speakers", help="Expérimental : détecter les locuteurs pour les tirets de dialogue.")] = None,
    songs: Annotated[str, typer.Option(
        help="Paroles chantées : italic (usage professionnel), drop (retirées), keep (telles quelles). "
             "Défaut : [songs] style, sinon italic.")] = "",
    bilingual: Annotated[Optional[bool], typer.Option(
        "--bilingual/--no-bilingual",
        help="Écrire aussi Film.<langue>.bilingue.ass : VO en haut, traduction en bas (défaut : [bilingual] enabled).")] = None,
    config: ConfigOption = None,
) -> None:
    """Transcrit la VO et écrit Film.<langue>.srt, puis ses traductions avec --to."""
    cfg = config_module.load(config)
    from subtil.pipeline import PipelineError, run as run_pipeline

    try:
        run_pipeline(video, cfg, track, language, force, output_dir, separation, to, context, allow_cloud_text,
                     condense, allow_cloud_images, speakers, songs or None, bilingual, log=typer.echo)
    except PipelineError as e:
        typer.secho(str(e), fg="red")
        raise typer.Exit(1)


@app.command()
def ui(
    port: Annotated[Optional[int], typer.Option(help="Port de l'interface (8765 par défaut).")] = None,
    browser: Annotated[Optional[bool], typer.Option(
        help="Ouvrir le navigateur (oui par défaut, non avec --reseau).")] = None,
    reseau: Annotated[bool, typer.Option(
        "--reseau", help="Ouvrir l'interface aux autres PC du réseau local, avec un mot de passe : "
                         "Subtil tourne sur la machine qui a la carte graphique, on l'utilise depuis un autre PC.")] = False,
    config: ConfigOption = None,
) -> None:
    """Ouvre l'interface de Subtil dans le navigateur (cette machine seulement, sauf avec --reseau)."""
    from subtil.ui.access import PASSWORD_ENV
    from subtil.ui.server import serve

    cfg = config_module.load(config)
    settings = cfg.data.get("interface", {})
    network = reseau or bool(settings.get("network", False))
    if network and not os.environ.get(PASSWORD_ENV):
        typer.echo("Interface ouverte au réseau local : choisir le mot de passe que les autres PC devront donner.")
        password = typer.prompt("Mot de passe", hide_input=True, confirmation_prompt="Le retaper").strip()
        if len(password) < 8:
            typer.secho("Au moins 8 caractères.", fg="red")
            raise typer.Exit(1)
        env = config_module.save_env(cfg, PASSWORD_ENV, password)
        typer.echo(f"Mot de passe gardé dans {env} ({PASSWORD_ENV}) : le modifier ou l'effacer là.")
    serve(config, port or int(settings.get("port", 8765)), not network if browser is None else browser, network)


@app.command()
def batch(
    folder: Annotated[Path, typer.Argument(exists=True, file_okay=False, help="Dossier de films.")],
    to: Annotated[list[str], typer.Option("--to", help="Langues voulues, répétable : --to fr --to en.")],
    recursive: Annotated[bool, typer.Option(help="Parcourir aussi les sous-dossiers.")] = False,
    output_dir: Annotated[Optional[Path], typer.Option(help="Dossier des .srt (défaut : à côté de chaque film).")] = None,
    dry_run: Annotated[bool, typer.Option(help="Montrer ce qui serait fait, sans rien calculer ni écrire.")] = False,
    allow_cloud_text: Annotated[bool, typer.Option(
        help="Autoriser l'envoi du texte des dialogues (jamais l'audio) au service de traduction.")] = False,
    songs: Annotated[str, typer.Option(
        help="Paroles chantées : italic (usage professionnel), drop (retirées), keep (telles quelles). "
             "Défaut : [songs] style, sinon italic.")] = "",
    bilingual: Annotated[Optional[bool], typer.Option(
        "--bilingual/--no-bilingual",
        help="Écrire aussi Film.<langue>.bilingue.ass : VO en haut, traduction en bas (défaut : [bilingual] enabled).")] = None,
    config: ConfigOption = None,
) -> None:
    """Sous-titre tous les films d'un dossier qui n'ont pas encore leurs .srt."""
    cfg = config_module.load(config)
    from subtil.batch import run_batch

    run_batch(folder, cfg, to, recursive, output_dir, dry_run, allow_cloud_text, songs or None, bilingual,
              log=typer.echo)


@app.command("translate-srt")
def translate_srt(
    source: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help="Sous-titres de la VO (.srt).")],
    source_language: Annotated[str, typer.Option("--from", help="Langue de la VO (it, en...).")],
    targets: Annotated[list[str], typer.Option("--to", help="Langue d'arrivée, répétable : --to fr --to en.")],
    model: Annotated[Optional[str], typer.Option(help="Modèle (défaut : [translate] model).")] = None,
    base_url: Annotated[Optional[str], typer.Option(help="API compatible OpenAI (défaut : [translate] base_url).")] = None,
    api_key_env: Annotated[Optional[str], typer.Option(
        help="Variable contenant la clé (défaut : [translate] api_key_env).")] = None,
    context: Annotated[str, typer.Option(help="Titre, synopsis, personnages : tout ce qui aide le traducteur.")] = "",
    reference: Annotated[Optional[Path], typer.Option(
        help="Traduction professionnelle de référence, pour mesurer (une seule langue d'arrivée).")] = None,
    output_dir: Annotated[Optional[Path], typer.Option(help="Dossier des .srt (défaut : à côté de la source).")] = None,
    fiche: Annotated[bool, typer.Option(
        help="Préparer une fiche du film (relisible dans <film>.fiche.json) au lieu d'envoyer le film entier à chaque lot.")] = True,
    condense: Annotated[bool, typer.Option(help="Raccourcir les traductions trop rapides à lire.")] = True,
    config: ConfigOption = None,
) -> None:
    """Traduit un fichier SRT depuis la VO, avec le contexte du film entier."""
    cfg = config_module.load(config)
    from subtil import languages
    from subtil.export import srt
    from subtil.pipeline import PipelineError, chat_model
    from subtil.translate import READABILITY, Readability, translate

    source_language = languages.normalize(source_language) or source_language
    try:
        chat = chat_model(cfg, model, base_url, api_key_env)
    except PipelineError as e:
        typer.secho(str(e), fg="red")
        raise typer.Exit(1)
    typer.echo(f"Modèle {chat.model} ; envoyé hors de la machine : {', '.join(chat.sends) or 'rien'}")
    cues = srt.parse(source.read_text(encoding="utf-8", errors="replace"))
    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
    stem = re.sub(rf"\.{re.escape(source_language)}$", "", source.stem)
    targets = [languages.normalize(t) or t for t in targets]
    brief = None
    if fiche:
        from subtil import brief as film_brief

        path = (output_dir or source.parent) / f"{stem}.fiche.json"
        typer.echo(f"Fiche du film : {path}")
        brief = film_brief.load_or_build(path, cues, source_language, targets, chat, context)
    for target in targets:
        translated = translate(cues, source_language, target, chat, context, brief, log=typer.echo)
        if condense:
            from subtil.condense import condense as condense_cues

            translated = condense_cues(translated, cues, source_language, target, chat,
                                       READABILITY.get(target, Readability()), brief, log=typer.echo)
        out = (output_dir or source.parent) / f"{stem}.{target}.srt"
        out.write_text(srt.render(translated), encoding="utf-8", newline="\r\n")
        typer.echo(f"{len(translated)} sous-titres écrits dans {out}")
        if reference:
            from subtil.evaluation.translation import score_translation

            ref = srt.parse(reference.read_text(encoding="utf-8", errors="replace"))
            s = score_translation(translated, ref, READABILITY.get(target, Readability()))
            typer.echo(f"chrF {s.chrf:.1f} ; {s.chars} caractères (référence {s.reference_chars}) ; "
                       f"trop rapides {s.too_fast}/{s.cues} (référence {s.reference_too_fast}/{len(ref)}) ; "
                       f"lignes trop longues {s.too_long}")


@app.command("eval")
def evaluate(
    label: Annotated[str, typer.Option(help="Nom de la mesure, repris dans le nom du rapport.")] = "",
    corpus: Annotated[Path, typer.Option(help="Liste des films de référence.")] = Path("eval/corpus.toml"),
    separation: Annotated[bool, typer.Option(help="Isoler les voix avant la transcription.")] = True,
    force: Annotated[bool, typer.Option(help="Refaire la transcription des tranches déjà traitées.")] = False,
    windows: Annotated[int, typer.Option(help="Tranches par film.")] = 3,
    window_seconds: Annotated[float, typer.Option(help="Durée de chaque tranche, en secondes.")] = 300.0,
    films: Annotated[Optional[int], typer.Option(help="Limiter aux N premiers films du corpus.")] = None,
    engine: Annotated[Optional[list[str]], typer.Option(
        help="Moteur STT à mesurer (qwen3-asr, whisper-xxl), à la place de ceux de la configuration.")] = None,
    config: ConfigOption = None,
) -> None:
    """Mesure la qualité sur un corpus de films dont les sous-titres de la VO servent de référence."""
    cfg = config_module.load(config)
    library = cfg.data.get("eval", {}).get("library")
    if not library:
        typer.secho("Préciser le dossier des films dans la configuration : [eval] library = \"...\"", fg="red")
        raise typer.Exit(1)
    from subtil.evaluation import runner

    runner.run(cfg, corpus, Path(library), label, separation, force, windows, window_seconds, films,
               engine, log=typer.echo)
