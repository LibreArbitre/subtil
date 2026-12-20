"""Lance la chaîne sur des tranches de chaque film du corpus et compare aux références."""

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from subtil.config import Config
from subtil.evaluation import corpus
from subtil.evaluation.metrics import Score, clean_reference, normalize, score
from subtil.evaluation.segmentation import SegmentationScore, score_segmentation
from subtil.export import srt
from subtil.pipeline import process
from subtil.stt.registry import build_engines

POSITIONS = (0.2, 0.5, 0.8)  # milieux des tranches, en fraction de la durée du film
# En dessous, la tranche ne mesure rien de fiable : générique, action muette, ou scène dans une
# autre langue que les sous-titres ne traduisent qu'en partie (John Wick 4 à Osaka).
MIN_REFERENCE_CUES = 15


def _film_dir(cfg: Config, film: corpus.Film) -> Path:
    digest = hashlib.sha1(film.file.encode("utf-8")).hexdigest()[:8]
    return cfg.work_dir / "eval" / f"{Path(film.file).stem[:40].strip()}-{digest}"


def run(cfg: Config, corpus_file: Path, library: Path, label: str, separation: bool = True, force: bool = False,
        windows: int = 3, window_seconds: float = 300.0, limit: int | None = None,
        engine_names: list[str] | None = None, log: Callable[[str], None] = print) -> dict:
    films = corpus.load(corpus_file)[:limit]
    engines = build_engines(cfg, log, engine_names)
    positions = POSITIONS[:windows] if windows <= len(POSITIONS) else [(k + 0.5) / windows for k in range(windows)]
    report: dict = {"label": label, "date": time.strftime("%Y-%m-%d %H:%M"), "separation": separation,
                    "separation_model": cfg.separation_model if separation else None,
                    "engines": [e.name for e in engines], "films": []}
    out = cfg.work_dir / "eval" / f"rapport-{time.strftime('%Y%m%d-%H%M')}-{label or 'sans-nom'}.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    for n, film in enumerate(films, 1):
        video = library / film.file
        log(f"[{n}/{len(films)}] {film.file}")
        entry: dict = {"file": film.file, "language": film.language, "windows": []}
        try:
            audio, subtitle = corpus.pick_streams(video, film)
            total = corpus.duration(video)
        except Exception as e:  # film absent, pistes introuvables : on le signale et on continue
            log(f"  ignoré : {e}")
            entry["error"] = str(e)
            report["films"].append(entry)
            continue
        folder = _film_dir(cfg, film)
        folder.mkdir(parents=True, exist_ok=True)

        for k, position in enumerate(positions):
            start = max(0.0, position * total - window_seconds / 2)
            row: dict = {"start": round(start, 1)}
            entry["windows"].append(row)
            try:
                s = _window(cfg, film, video, audio, subtitle, start, window_seconds, folder, k,
                            separation, force, engines, log)
            except Exception as e:  # une tranche en échec ne doit pas arrêter toute la mesure
                row["error"] = f"{type(e).__name__}: {e}"
                log(f"  tranche {k + 1} : ERREUR {row['error'][:200]}")
                continue
            if s is None:
                row["skipped"] = "trop peu de répliques de référence"
                log(f"  tranche {k + 1} : ignorée, trop peu de répliques de référence")
                continue
            s, seg = s
            row.update(asdict(s))
            row["segmentation"] = asdict(seg)
            log(f"  tranche {k + 1} : WER {s.wer:.1%}, manqués {s.missed:.1%}, "
                f"calage médian {s.median_offset:+.2f} s, à 0,5 s près {s.within(0.5):.0%}")
        report["films"].append(entry)
        # Rapport réécrit après chaque film : une mesure interrompue garde ce qui est fait.
        out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    errors = sum(1 for e in report["films"] for w in e.get("windows", []) if "error" in w)
    errors += sum(1 for e in report["films"] if "error" in e)
    log("")
    log(summary(report))
    if errors:
        log(f"\n{errors} film(s) ou tranche(s) en erreur : voir le rapport.")
    log(f"\nRapport complet : {out}")
    return report


def _window(cfg: Config, film: corpus.Film, video: Path, audio: int, subtitle: int, start: float,
            length: float, folder: Path, k: int, separation: bool, force: bool, engines: list,
            log: Callable[[str], None]) -> tuple[Score, SegmentationScore] | None:
    clip, reference_file = folder / f"w{k}.mkv", folder / f"w{k}.ref.srt"
    if not clip.exists() or not reference_file.exists():
        log(f"  tranche {k + 1} : extraction à {start / 60:.1f} min")
        corpus.extract_window(video, audio, subtitle, start, length, clip, reference_file)
    reference = srt.parse(reference_file.read_text(encoding="utf-8", errors="replace"))
    if len(reference) < MIN_REFERENCE_CUES:
        return None
    result = process(clip, cfg, 0, film.language, force, separation, engines, work=folder / f"w{k}", log=lambda _: None)
    s = score(reference, result.words())
    # Les répliques purement descriptives ([musique]) ne sont pas des dialogues à découper.
    dialogue = [c for c in reference if normalize(clean_reference(c.text))]
    return s, score_segmentation(result.cues, dialogue, s.median_offset)


def film_score(entry: dict) -> Score | None:
    """Score du film, chaque tranche ramenée autour de son propre décalage : les sous-titres de
    référence d'un fichier peuvent être décalés différemment selon l'endroit (Full Metal Jacket :
    -6,2 s à 20 min, -0,4 s à 56 min, faits pour un autre montage)."""
    rows = [w for w in entry.get("windows", []) if "ref_words" in w]
    if not rows:
        return None
    total = Score()
    for w in rows:
        total = total + Score(**{k: w[k] for k in Score.__dataclass_fields__}).centered()
    return total


def shifted_windows(entry: dict, limit: float = 1.0) -> list[float]:
    """Débuts (en minutes) des tranches dont la référence est décalée de plus de limit secondes."""
    return [round(w["start"] / 60, 1) for w in entry.get("windows", [])
            if w.get("offsets") and abs(Score(offsets=w["offsets"]).median_offset) > limit]


def summary(report: dict) -> str:
    """±0,25 s et ±0,5 s = part des répliques calées à cette précision, chaque tranche ramenée
    autour de son décalage avec la référence (qui vient souvent du fichier lui-même)."""
    header = f"{'Film':42s} {'WER':>6s} {'Manqués':>8s} {'±0,25s':>7s} {'±0,5s':>6s}  Référence décalée (min)"
    lines = [f"Évaluation « {report['label']} » ({report['date']}), séparation : {report['separation']}", header]
    by_language: dict[str, Score] = {}
    for entry in report["films"]:
        s = film_score(entry)
        if s is None:
            lines.append(f"{entry['file'][:42]:42s} {'(rien de mesurable)':>24s}")
            continue
        by_language[entry["language"]] = by_language.get(entry["language"], Score()) + s
        shifted = shifted_windows(entry)
        lines.append(_row(entry["file"][:42], s) + (f"  {shifted}" if shifted else ""))
    lines.append("")
    for language, s in sorted(by_language.items()):
        lines.append(_row(f"TOTAL {language}", s))

    lines += ["", f"Découpage (référence : sous-titres du film ; brefs < 0,833 s ; rapides > 20 car./s)",
              f"{'Film':42s} {'Nous/Réf':>9s} {'Brefs':>6s} {'Rapides':>8s} {'Débuts F1':>10s}"]
    total = SegmentationScore()
    for entry in report["films"]:
        rows = [w["segmentation"] for w in entry.get("windows", []) if "segmentation" in w]
        if not rows:
            continue
        seg = SegmentationScore()
        for r in rows:
            seg = seg + SegmentationScore(**r)
        total = total + seg
        lines.append(_segmentation_row(entry["file"][:42], seg))
    lines.append(_segmentation_row("TOTAL", total))
    return "\n".join(lines)


def _segmentation_row(name: str, s: SegmentationScore) -> str:
    return (f"{name:42s} {s.cues:4d}/{s.ref_cues:<4d} {s.short / s.cues if s.cues else 0:6.0%} "
            f"{s.fast / s.cues if s.cues else 0:8.0%} {s.f1:10.2f}")


def _row(name: str, s: Score) -> str:
    return f"{name:42s} {s.wer:6.1%} {s.missed:8.1%} {s.within(0.25):7.0%} {s.within(0.5):6.0%}"
