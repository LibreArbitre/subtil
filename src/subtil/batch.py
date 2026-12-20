"""Traitement par lot d'une vidéothèque : chaque film sans sous-titres, sans surveillance.

Un film en échec ou dont la VO est incertaine n'arrête pas le lot : il est noté dans le
rapport avec la raison, pour être repris à la main (subtil run --track N). Les étapes déjà
faites sont gardées dans le dossier de travail : relancer le lot reprend où il s'était arrêté.
"""

import json
import re
import subprocess
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from subtil import languages
from subtil.config import Config
from subtil.export import srt
from subtil.media.probe import probe
from subtil.pipeline import PipelineError, choose_vo_track, label_untagged, run
from subtil.workdir import film_workdir

VIDEO_EXTENSIONS = {".mkv", ".mp4", ".m2ts", ".avi", ".mov"}


@dataclass
class Item:
    file: str
    status: str = "à faire"  # à faire, fait, déjà sous-titré, VO incertaine, erreur
    track: int | None = None
    language: str | None = None
    detail: str = ""
    seconds: float = 0.0
    outputs: list[str] = field(default_factory=list)


def find_videos(folder: Path, recursive: bool) -> list[Path]:
    pattern = "**/*" if recursive else "*"
    return sorted(p for p in folder.glob(pattern) if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS)


def embedded_subtitles(video: Path) -> set[str]:
    """Langues des pistes de sous-titres complètes déjà dans le fichier (les forcées ne comptent pas)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "s", "-show_entries",
                          "stream_tags=language,title:stream_disposition=forced", "-of", "json", str(video)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    found = set()
    for s in json.loads(out or "{}").get("streams", []):
        tags = s.get("tags", {})
        forced = s.get("disposition", {}).get("forced") or re.search(r"forc", tags.get("title", ""), re.I)
        if not forced and (language := languages.normalize(tags.get("language"))):
            found.add(language)
    return found


def plan(video: Path, targets: list[str], output_dir: Path | None, dubs: tuple[str, ...],
         cfg: Config | None = None, log: Callable[[str], None] = print) -> Item:
    """Ce qui serait fait pour ce film, sans rien calculer : item.detail liste les langues à produire."""
    item = Item(str(video))
    destination = (output_dir / video.name) if output_dir else video
    try:
        embedded = embedded_subtitles(video)
    except Exception:
        embedded = set()
    missing = [t for t in targets if t not in embedded and not srt.srt_path(destination, t).exists()]
    if not missing:
        item.status = "déjà sous-titré"
        item.detail = "pistes intégrées ou .srt pour " + ", ".join(targets)
        return item
    try:
        media = probe(video)
        if cfg is not None:
            media = label_untagged(media, video, cfg, film_workdir(cfg.work_dir, video), lambda m: log(f"    {m}"))
        track = choose_vo_track(media, targets, dubs)
    except PipelineError as e:
        item.status, item.detail = "VO incertaine", str(e)
        return item
    except Exception as e:  # fichier illisible, ffprobe en échec
        item.status, item.detail = "erreur", f"{type(e).__name__}: {e}"
        return item
    item.track, item.language = track.index, languages.normalize(track.language)
    item.detail = ",".join(missing)
    if item.language is None:
        item.status, item.detail = "VO incertaine", f"langue de la piste {track.index} inconnue ({track.language!r})"
    return item


def run_batch(folder: Path, cfg: Config, targets: list[str], recursive: bool = False,
              output_dir: Path | None = None, dry_run: bool = False, allow_cloud_text: bool = False,
              songs: str | None = None, bilingual: bool | None = None,
              log: Callable[[str], None] = print) -> list[Item]:
    targets = [languages.normalize(t) or t for t in targets]
    dubs = tuple(cfg.data.get("batch", {}).get("dub_languages", ["fr"]))
    videos = find_videos(folder, recursive)
    log(f"{len(videos)} vidéos dans {folder}")
    items: list[Item] = []
    report = cfg.work_dir / f"lot-{time.strftime('%Y%m%d-%H%M')}.json"
    report.parent.mkdir(parents=True, exist_ok=True)

    for n, video in enumerate(videos, 1):
        item = plan(video, targets, output_dir, dubs, cfg, log)
        items.append(item)
        prefix = f"[{n}/{len(videos)}] {video.name}"
        if item.status != "à faire":
            log(f"{prefix} : {item.status} ({item.detail})")
            continue
        wanted = [t for t in item.detail.split(",") if t and t != item.language]
        log(f"{prefix} : VO piste {item.track} ({item.language}) -> {', '.join(wanted) or 'VO seule'}")
        if dry_run:
            continue
        started = time.time()
        try:
            paths = run(video, cfg, item.track, item.language, output_dir=output_dir, targets=wanted,
                        allow_cloud_text=allow_cloud_text, songs=songs, bilingual=bilingual,
                        log=lambda m: log(f"    {m}"))
            item.status, item.outputs = "fait", [str(p) for p in paths]
        except Exception as e:  # un film en échec ne doit pas arrêter le lot
            item.status, item.detail = "erreur", f"{type(e).__name__}: {e}"
            log(f"    ERREUR {item.detail[:300]}")
        item.seconds = round(time.time() - started)
        report.write_text(json.dumps([asdict(i) for i in items], ensure_ascii=False, indent=1), encoding="utf-8")

    counts: dict[str, int] = {}
    for item in items:
        counts[item.status] = counts.get(item.status, 0) + 1
    log("Bilan : " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if not dry_run:
        report.write_text(json.dumps([asdict(i) for i in items], ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"Rapport : {report}")
    return items
