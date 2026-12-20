"""Enchaînement des étapes, avec reprise : une étape déjà faite n'est pas refaite."""

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from subtil import doubts, edits, estimate, languages
from subtil.brief import SONG_STYLES
from subtil.config import Config
from subtil.export import ass, srt
from subtil.media.audio import extract_dialogue, extract_for_separation, separate_vocals, to_mono_16k
from subtil.media.probe import MediaInfo, probe
from subtil.models import AudioTrack, Cue, Transcript, Word
from subtil.segment import Rules, segment
from subtil.shots import detect as detect_shots
from subtil.stt.base import SttEngine, pick_engine
from subtil.stt.registry import build_engines
from subtil.vad import detect_speech
from subtil.workdir import film_workdir


class PipelineError(Exception):
    pass


def choose_track(media: MediaInfo, index: int | None) -> AudioTrack:
    tracks = media.audio_tracks
    if not tracks:
        raise PipelineError("Aucune piste audio dans ce fichier.")
    if index is not None:
        if not 0 <= index < len(tracks):
            raise PipelineError(f"Piste audio {index} inexistante (0 à {len(tracks) - 1}).")
        return tracks[index]
    if len(tracks) > 1:
        # Impossible de distinguer à coup sûr la VO d'un doublage : on demande.
        raise PipelineError("Plusieurs pistes audio : choisir la VO avec --track (voir `subtil probe`).")
    return tracks[0]


def _dialogue_wav(video: Path, track: AudioTrack, work: Path, model: str | None, cfg: Config,
                  force: bool, log: Callable[[str], None]) -> Path:
    """WAV mono 16 kHz des dialogues, voix isolées de la musique et des effets si model est donné."""
    if model is None:
        wav = work / f"dialogue.a{track.index}.wav"
        if force or not wav.exists():
            log("Extraction des dialogues...")
            extract_dialogue(video, track, wav)
        return wav

    stem = Path(model).stem
    wav = work / f"dialogue.a{track.index}.{stem}.wav"
    if force or not wav.exists():
        source = work / f"source.a{track.index}.wav"
        vocals = work / f"vocals.a{track.index}.{stem}.wav"
        log("Extraction de la piste audio...")
        extract_for_separation(video, track, source)
        log(f"Séparation des voix ({model})...")
        separate_vocals(source, vocals, model, cfg.separation_models)
        to_mono_16k(vocals, wav)
        # Fichiers 44,1 kHz intermédiaires : environ 1,6 Go pour un film de 2 h.
        source.unlink()
        vocals.unlink()
    return wav


@dataclass
class Result:
    language: str
    transcript: Transcript  # temps du WAV
    cues: list[Cue]  # temps du lecteur
    offset: float  # du WAV vers le lecteur

    def words(self) -> list[Word]:
        return [replace(w, start=w.start + self.offset, end=w.end + self.offset) for w in self.transcript.words()]


NOT_DIALOGUE = re.compile(r"comment|descri|audio ?desc|\bad\b|malvoyant", re.IGNORECASE)


def label_untagged(media: MediaInfo, video: Path, cfg: Config, work: Path,
                   log: Callable[[str], None] = print) -> MediaInfo:
    """Détecte la langue des pistes de dialogue sans étiquette (Whisper, si configuré)."""
    untagged = [t for t in media.audio_tracks
                if languages.normalize(t.language) is None and not NOT_DIALOGUE.search(t.title or "")]
    if not untagged:
        return media
    try:
        detector = build_engines(cfg, log, ["whisper-xxl"])[0]
    except ValueError:
        log("Pistes sans langue, et pas de Whisper configuré pour la détecter ([stt.whisper-xxl]).")
        return media
    from subtil.language_id import detect

    work.mkdir(parents=True, exist_ok=True)
    tracks = []
    for t in media.audio_tracks:
        if t in untagged:
            found = detect(video, t, media.duration, detector, work)
            log(f"Piste {t.index} sans langue : détectée {found or 'incertaine'}")
            t = replace(t, language=found or t.language)
        tracks.append(t)
    return replace(media, audio_tracks=tracks)


def choose_vo_track(media: MediaInfo, targets: list[str], dubs: tuple[str, ...] = ("fr",)) -> AudioTrack:
    """Piste de la VO pour un traitement sans surveillance ; PipelineError si le doute subsiste.

    Jamais un doublage : un doublage est réenregistré, son texte et son rythme diffèrent de
    l'image. Ordre : piste marquée originale ; sinon on écarte les langues de doublage du
    marché (dubs : la VF d'une édition française), puis, s'il reste plusieurs langues, les
    langues d'arrivée (l'italien plutôt que le doublage anglais d'une édition internationale).
    """
    tracks = [t for t in media.audio_tracks if not NOT_DIALOGUE.search(t.title or "")]
    if not tracks:
        raise PipelineError("Aucune piste audio de dialogue.")
    if len({languages.normalize(t.language) for t in tracks}) == 1 and languages.normalize(tracks[0].language) in dubs:
        # Seule langue = une langue de doublage du marché : VO (film français) ou doublage
        # (12 Years a Slave en VF seule) ? Le fichier ne permet pas de trancher.
        raise PipelineError(f"Seule langue disponible : {tracks[0].language}, VO ou doublage ? "
                            "Si c'est bien la VO, lancer subtil run sur ce film.")
    if len(tracks) == 1:
        return tracks[0]
    originals = [t for t in tracks if t.original]
    if len(originals) == 1:
        return originals[0]
    candidates = tracks
    for excluded in (set(dubs), set(targets)):
        remaining = [t for t in candidates if languages.normalize(t.language) not in excluded]
        if remaining:
            candidates = remaining
        if len({languages.normalize(t.language) for t in candidates}) == 1:
            # Même langue en plusieurs pistes (5.1 et stéréo) : la plus riche, le canal central y isole les voix.
            return max(candidates, key=lambda t: t.channels)
    listing = ", ".join(f"{t.index}: {t.language or '?'} « {t.title or ''} »" for t in tracks)
    raise PipelineError(f"VO incertaine entre plusieurs pistes ({listing}) : la préciser avec --track.")


def run(video: Path, cfg: Config, track_index: int | None = None, language: str | None = None,
        force: bool = False, output_dir: Path | None = None, separation: bool = True,
        targets: list[str] | None = None, context: str = "", allow_cloud_text: bool = False,
        condense_text: bool = True, allow_cloud_images: bool = False, speakers: bool | None = None,
        songs: str | None = None, bilingual: bool | None = None, log: Callable[[str], None] = print) -> list[Path]:
    """Sous-titres de la VO, puis leurs traductions (Film.it.srt, Film.fr.srt, Film.en.srt), et sur demande
    une version bilingue par traduction (Film.fr.bilingue.ass : VO en haut, traduction en bas)."""
    if songs and songs not in SONG_STYLES:
        raise PipelineError(f"Paroles chantées : {songs!r} inconnu ({', '.join(SONG_STYLES)}).")
    if output_dir:  # créé avant le calcul : un chemin impossible échoue tout de suite, pas après la transcription
        output_dir.mkdir(parents=True, exist_ok=True)
    media = probe(video)
    duration = media.duration
    if track_index is None and len(media.audio_tracks) > 1:
        # Même choix que l'interface et le traitement par lot : jamais un doublage, et en cas de doute on demande.
        try:
            track = choose_vo_track(media, targets or [])
        except PipelineError as e:
            raise PipelineError(f"{e} Choisir la VO avec --track (voir `subtil probe`).") from e
        track_index = track.index
        log(f"VO choisie : piste {track.index} ({track.language or 'langue inconnue'})")
    work = film_workdir(cfg.work_dir, video)
    wanted = len([t for t in targets or [] if t != (languages.normalize(language) if language else None)])
    guess = estimate.estimate(cfg.work_dir, duration, not force and estimate.transcribed(work, track_index))
    log(f"Estimation sur cette machine : {estimate.describe(guess, wanted)}")
    started = time.time()
    result = process(video, cfg, track_index, language, force, separation, speakers=speakers, log=log)
    gpu = time.time() - started
    # Quelques pour cent de la durée du film : séparation et transcription reprises du cache, rien à mesurer.
    gpu_measured = gpu if gpu > 0.05 * duration else None
    target = (output_dir / video.name) if output_dir else video
    paths = [srt.write(result.cues, target, result.language)]
    log(f"{len(result.cues)} sous-titres écrits dans {paths[0]}")
    doubts.save(work / f"doutes.{result.language}.json", result.cues, result.language)
    timings: dict = {}
    if targets:
        paths += translate_all(result, video, cfg, targets, context, allow_cloud_text, output_dir, condense_text,
                               allow_cloud_images, songs, log, timings, bilingual)
    if timings.get("cost") is not None:
        log(f"Coût de la traduction : {timings['cost']:.2f} $".replace(".", ","))
    estimate.record(cfg.work_dir, duration, gpu_measured, timings.get("brief"), timings.get("translate", []),
                    timings.get("cost"))
    return paths


def _with_speakers(words: list[Word], wav: Path, cfg: Config, log: Callable[[str], None]) -> list[Word]:
    """Locuteur de chaque mot, par la diarisation de Faster-Whisper-XXL (expérimental)."""
    from subtil.speakers import assign, diarize

    settings = cfg.data.get("speakers", {})
    executable = cfg.data.get("stt", {}).get("whisper-xxl", {}).get("executable")
    if not executable:
        log("Locuteurs : pas de Faster-Whisper-XXL configuré ([stt.whisper-xxl] executable), étape sautée.")
        return words
    log("Diarisation (qui parle quand)...")
    turns = diarize(wav, executable, settings.get("model", "pyannote_v3.1"), settings.get("device", "cuda"))
    log(f"{len({t[2] for t in turns})} locuteurs, {len(turns)} tours de parole")
    return assign(words, turns)


def process(video: Path, cfg: Config, track_index: int | None = None, language: str | None = None,
            force: bool = False, separation: bool = True, engines: list[SttEngine] | None = None,
            work: Path | None = None, speakers: bool | None = None, log: Callable[[str], None] = print) -> Result:
    """Toutes les étapes jusqu'aux sous-titres, sans rien écrire à côté de la vidéo."""
    work = work or film_workdir(cfg.work_dir, video)
    work.mkdir(parents=True, exist_ok=True)
    log(f"Dossier de travail : {work}")

    media = probe(video)
    track = choose_track(media, track_index)
    lang = languages.normalize(language) or languages.normalize(track.language)
    if lang is None:
        media = label_untagged(media, video, cfg, work, log)
        track = media.audio_tracks[track.index]
        lang = languages.normalize(track.language)
    if lang is None:
        raise PipelineError(f"Langue de la piste inconnue ({track.language!r}) : la préciser avec --language.")
    log(f"Piste {track.index} : {track.codec} {track.channel_layout or track.channels}, langue {lang}")

    wav = _dialogue_wav(video, track, work, cfg.separation_model if separation else None, cfg, force, log)

    speech_file = work / f"{wav.stem}.speech.json"
    if force or not speech_file.exists():
        log("Détection de la parole (VAD)...")
        speech_file.write_text(json.dumps(detect_speech(wav)), encoding="utf-8")
    speech = [tuple(z) for z in json.loads(speech_file.read_text(encoding="utf-8"))]
    log(f"{len(speech)} zones de parole, {sum(e - s for s, e in speech) / 60:.1f} min au total")

    engine = pick_engine(engines if engines is not None else build_engines(cfg, log), lang)
    transcript_file = work / f"{wav.stem}.{lang}.{engine.name}.json"
    if force or not transcript_file.exists():
        log(f"Transcription avec {engine.name}...")
        engine.transcribe(wav, speech, lang).save(transcript_file)
    transcript = Transcript.load(transcript_file)

    # Les temps du WAV partent du début de la piste : on les ramène à l'horloge du lecteur.
    offset = track.start_time - media.start_time
    cuts: list[float] = []
    if media.fps is not None:  # pas de vidéo, pas de plans (tranches d'évaluation, fichiers audio)
        shots_file = work / "shots.json"
        if force or not shots_file.exists():
            log("Détection des changements de plan...")
            shots_file.write_text(json.dumps(detect_shots(video)), encoding="utf-8")
        cuts = [t - offset for t in json.loads(shots_file.read_text(encoding="utf-8"))]
        log(f"{len(cuts)} changements de plan")

    words = transcript.words()
    if speakers if speakers is not None else cfg.data.get("speakers", {}).get("enabled", False):
        words = _with_speakers(words, wav, cfg, log)

    fps = media.fps or 24.0
    sep = "" if lang in languages.NO_SPACE_LANGUAGES else " "
    cues = segment(words, Rules(min_gap=2 / fps), sep, cuts)
    cues = [replace(c, start=c.start + offset, end=c.end + offset) for c in cues]
    return Result(lang, transcript, cues, offset)


def chat_model(cfg: Config, model: str | None = None, base_url: str | None = None, api_key_env: str | None = None):
    """Modèle de traduction de [translate]. Aucun modèle par défaut : chacun consomme un quota ou
    des crédits, le choix doit être explicite."""
    from subtil.llm import OPENROUTER, ChatModel

    settings = cfg.data.get("translate", {})
    name = model or settings.get("model")
    if not name:
        raise PipelineError("Aucun modèle de traduction choisi : préciser [translate] model dans la configuration.")
    return ChatModel(name, base_url=base_url or settings.get("base_url", OPENROUTER),
                     api_key_env=api_key_env or settings.get("api_key_env", "OPENROUTER_API_KEY"),
                     reasoning_effort=settings.get("reasoning_effort"))


def translate_all(result: Result, video: Path, cfg: Config, targets: list[str], context: str = "",
                  allow_cloud_text: bool = False, output_dir: Path | None = None, condense_text: bool = True,
                  allow_cloud_images: bool = False, songs: str | None = None,
                  log: Callable[[str], None] = print, timings: dict | None = None,
                  bilingual: bool | None = None) -> list[Path]:
    """Fiche du film, puis par langue : traduction depuis la VO et boucle de lisibilité.
    Les paroles chantées repérées par la fiche sont mises en forme selon songs (voir brief.SONG_STYLES).
    timings reçoit les durées réelles (fiche, chaque langue) et le coût, pour affiner les estimations."""
    timings = timings if timings is not None else {}
    if bilingual is None:
        bilingual = cfg.data.get("bilingual", {}).get("enabled", False)
    from subtil import brief as film_brief
    from subtil.condense import condense
    from subtil.translate import READABILITY, Readability, translate

    chat = chat_model(cfg)
    if chat.sends and not (allow_cloud_text or cfg.data.get("cloud", {}).get("allow_text", False)):
        raise PipelineError(f"La traduction avec {chat.model} envoie le texte des dialogues à {chat.base_url}. "
                            "Autoriser avec --allow-cloud-text ou [cloud] allow_text = true, "
                            "ou choisir un modèle local ([translate] base_url).")
    log(f"Traduction : {chat.model} ({chat.base_url}) ; envoyé : {', '.join(sorted(chat.sends)) or 'rien'}")
    targets = [t for t in targets if t != result.language]
    work = film_workdir(cfg.work_dir, video)
    brief_file = work / f"fiche.{result.language}.json"
    started = time.time()
    fresh = not brief_file.exists() and not brief_file.with_name(f"bible.{result.language}.json").exists()
    brief = film_brief.load_or_build(brief_file, result.cues, result.language, targets, chat, context or video.stem)
    log(f"Fiche du film : {brief_file}")
    timings["brief"] = time.time() - started if fresh else None
    timings["translate"] = []
    if allow_cloud_images or cfg.data.get("cloud", {}).get("allow_images", False):
        from subtil.visuals import describe_scenes

        if probe(video).fps is not None:
            log("Description des scènes à partir des images clés...")
            brief = describe_scenes(brief, result.cues, video, chat, work / "images", log)
            brief_file.write_text(json.dumps(brief, ensure_ascii=False, indent=1), encoding="utf-8")
    style = songs or cfg.data.get("songs", {}).get("style", "italic")
    destination = (output_dir / video.name) if output_dir else video
    sung = sum(int(s.get("last", 0)) - int(s.get("first", 0)) + 1 for s in brief.get("songs", []) if isinstance(s, dict))
    if sung and style != "keep":
        # La VO est écrite avant la fiche : on la réécrit, chansons mises en forme.
        srt.write(film_brief.style_songs(result.cues, brief, style), destination, result.language)
        log(f"{sung} sous-titres chantés : {'en italique' if style == 'italic' else 'retirés'}")
    paths = []
    for target in targets:
        started = time.time()
        translated = translate(result.cues, result.language, target, chat, context or video.stem, brief, log)
        if condense_text:
            translated = condense(translated, result.cues, result.language, target, chat,
                                  READABILITY.get(target, Readability()), brief, log=log)
        # Les corrections faites à la main dans la relecture priment sur la nouvelle traduction.
        # Les répliques vides (inintelligibles, ou retirées à la main) ne sont pas écrites.
        styled = edits.apply(film_brief.style_songs(translated, brief, style), edits.load(work, target))
        paths.append(srt.write(styled, destination, target))
        log(f"{sum(1 for c in styled if c.text.strip())} sous-titres écrits dans {paths[-1]}")
        if bilingual:
            paths.append(ass.write(film_brief.style_songs(result.cues, brief, style), styled, destination, target))
            log(f"Version bilingue écrite dans {paths[-1]}")
        timings["translate"].append(time.time() - started)
    timings["cost"] = chat.cost
    return paths
