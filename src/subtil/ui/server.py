"""Serveur de l'interface : une petite API au-dessus de la chaîne, et une file de tâches.

Les tâches (un film, un dossier) passent une par une : il n'y a qu'un GPU. Les corrections de la
relecture, elles, sont immédiates (voir subtil.edits).
Par défaut, le serveur n'écoute que sur 127.0.0.1 : rien n'est accessible depuis le réseau.
Avec --reseau (carte graphique dans une autre machine), il s'ouvre au réseau local seulement,
derrière un mot de passe (voir subtil.ui.access).
"""

import hmac
import json
import os
import queue
import string
import threading
import time
import traceback
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from subtil import config as config_module
from subtil import doubts, edits, estimate, languages
from subtil.batch import VIDEO_EXTENSIONS, embedded_subtitles, run_batch
from subtil.export import srt
from subtil.media.probe import probe
from subtil.models import Cue
from subtil.pipeline import PipelineError, choose_vo_track, run
from subtil.ui.access import PASSWORD_ENV, PathMap, from_local_network, lan_address
from subtil.translate import READABILITY, Readability, cps, fit, is_dialogue
from subtil.workdir import film_workdir

STATIC = Path(__file__).parent / "static"
BROWSE_LIMIT = 300  # entrées affichées au plus par dossier ; le filtre trouve les autres
TARGET_LANGUAGES = ("fr", "en")


@dataclass
class Job:
    id: str
    kind: str  # film, lot, plan
    label: str
    params: dict
    status: str = "en attente"  # en attente, en cours, fini, erreur
    log: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    error: str = ""
    created: float = field(default_factory=time.time)
    started: float = 0.0
    finished: float = 0.0


PATH_PARAMS = ("path", "dir", "folder", "output_dir")


def create_app(config_path: Path | None = None, network: bool = False) -> Flask:
    cfg = config_module.load(config_path)
    app = Flask(__name__, static_folder=None)
    paths = PathMap(cfg.data.get("interface", {}).get("paths", {}))
    jobs: dict[str, Job] = {}
    todo: "queue.Queue[str]" = queue.Queue()

    def worker() -> None:
        while True:
            job = jobs[todo.get()]
            job.status, job.started = "en cours", time.time()
            log = job.log.append
            try:
                p = job.params
                if job.kind == "film":
                    paths = run(Path(p["path"]), cfg, p.get("track"), p.get("language"),
                                output_dir=Path(p["output_dir"]) if p.get("output_dir") else None,
                                targets=p.get("targets") or [], context=p.get("context", ""),
                                allow_cloud_text=p.get("allow_text", False), allow_cloud_images=p.get("allow_images", False),
                                speakers=p.get("speakers"), songs=p.get("songs"), bilingual=p.get("bilingual"),
                                log=log)
                    job.outputs = [str(x) for x in paths]
                else:
                    items = run_batch(Path(p["folder"]), cfg, p.get("targets") or [], p.get("recursive", False),
                                      Path(p["output_dir"]) if p.get("output_dir") else None,
                                      job.kind == "plan", p.get("allow_text", False), p.get("songs"),
                                      p.get("bilingual"), log=log)
                    job.outputs = [json.dumps(asdict(i), ensure_ascii=False) for i in items]
                job.status = "fini"
            except Exception as e:  # la tâche échoue, le serveur continue
                job.status, job.error = "erreur", f"{type(e).__name__}: {e}"
                log("ERREUR " + job.error)
                if not isinstance(e, PipelineError):
                    log(traceback.format_exc())
            job.finished = time.time()

    threading.Thread(target=worker, daemon=True).start()

    @app.before_request
    def guard():
        if not network:
            # Seul le navigateur de cette machine : un site piégé qui ferait pointer son nom vers
            # 127.0.0.1 (« DNS rebinding ») n'arrive pas avec le bon nom d'hôte.
            if request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
                abort(403, "Interface réservée à cette machine")
            return None
        if not from_local_network(request.remote_addr):
            abort(403, "Interface réservée au réseau local")
        expected = os.environ.get(PASSWORD_ENV, "")
        given = request.authorization.password if request.authorization else None
        if expected and given is not None and hmac.compare_digest(given.encode(), expected.encode()):
            return None
        if given is not None:
            time.sleep(1)  # freine qui essaierait les mots de passe un par un
        return (jsonify({"error": "Mot de passe demandé"}), 401,
                {"WWW-Authenticate": 'Basic realm="Subtil", charset="UTF-8"'})

    def local(raw: str) -> Path:
        """Chemin reçu de l'interface (copié sur un autre PC, peut-être) vu par cette machine."""
        return Path(paths.to_local(raw))

    def localize(p: dict) -> dict:
        return {k: (paths.to_local(v) if k in PATH_PARAMS and isinstance(v, str) and v else v) for k, v in p.items()}

    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        """Erreurs en JSON lisible pour l'interface, sans la page HTML de Flask."""
        return jsonify({"error": e.description}), e.code

    @app.errorhandler(Exception)
    def unexpected(e: Exception):
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

    def submit(kind: str, label: str, params: dict) -> dict:
        job = Job(uuid.uuid4().hex[:8], kind, label, params)
        jobs[job.id] = job
        todo.put(job.id)
        return {"id": job.id}

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/favicon.ico")
    def favicon():
        return send_from_directory(STATIC, "favicon.ico")

    @app.get("/static/<path:name>")
    def static_file(name: str):
        return send_from_directory(STATIC, name)

    @app.get("/api/config")
    def get_config():
        settings = cfg.data.get("translate", {})
        return jsonify({
            "model": settings.get("model"),
            "key_present": bool(os.environ.get(settings.get("api_key_env", "OPENROUTER_API_KEY"))),
            "allow_text": cfg.data.get("cloud", {}).get("allow_text", False),
            "allow_images": cfg.data.get("cloud", {}).get("allow_images", False),
            "speakers": cfg.data.get("speakers", {}).get("enabled", False),
            "songs": cfg.data.get("songs", {}).get("style", "italic"),
            "bilingual": cfg.data.get("bilingual", {}).get("enabled", False),
            "work_dir": str(cfg.work_dir),
            "languages": {code: name for code, (name, _) in sorted(languages.LANGUAGES.items(), key=lambda x: x[1][0])},
        })

    def key_name() -> str:
        return cfg.data.get("translate", {}).get("api_key_env", "OPENROUTER_API_KEY")

    @app.get("/api/credit")
    def credit():
        """Crédit de la clé OpenRouter (consommé, limite, restant), sans jamais renvoyer la clé."""
        key = os.environ.get(key_name(), "")
        if not key:
            return jsonify({"key": False})
        if "openrouter.ai" not in cfg.data.get("translate", {}).get("base_url", "https://openrouter.ai"):
            return jsonify({"key": True, "provider": "autre"})
        import urllib.error
        import urllib.request

        try:
            req = urllib.request.Request("https://openrouter.ai/api/v1/key", headers={"Authorization": f"Bearer {key}"})
            data = json.loads(urllib.request.urlopen(req, timeout=10).read())["data"]
        except (urllib.error.URLError, KeyError, ValueError) as e:
            return jsonify({"key": True, "error": f"clé refusée ou OpenRouter injoignable ({e})"})
        return jsonify({"key": True, "usage": data.get("usage"), "limit": data.get("limit"),
                        "remaining": data.get("limit_remaining"), "expires": data.get("expires_at")})

    @app.put("/api/key")
    def save_key():
        """Enregistre la clé dans .env (dossier de l'application) et la rend active tout de suite."""
        key = (request.get_json() or {}).get("key", "").strip()
        if not key or any(c.isspace() for c in key):
            abort(400, "Clé vide ou invalide")
        config_module.save_env(cfg, key_name(), key)
        return jsonify({"ok": True})

    listings: dict[str, tuple[float, list[tuple[str, bool]]]] = {}

    def entries_of(folder: Path) -> list[tuple[str, bool]]:
        """Contenu d'un dossier, gardé une minute : filtrer une vidéothèque de 30 000 films ne doit
        pas relire le partage réseau à chaque lettre tapée. Une seule lecture (os.scandir connaît
        déjà le type de chaque entrée), jamais une requête par film."""
        key = str(folder.resolve())
        cached = listings.get(key)
        if cached and time.time() - cached[0] < 60:
            return cached[1]
        with os.scandir(folder) as it:
            entries = [(e.name, e.is_dir()) for e in it if not e.name.startswith((".", "$"))]
        listings[key] = (time.time(), entries)
        return entries

    @app.get("/api/browse")
    def browse():
        raw = request.args.get("path", "").strip()
        query = request.args.get("q", "").strip().lower()
        if not raw:
            # Racines : les partages reliés aux chemins des autres PC, puis les disques (ou / sous Linux).
            disks = ([f"{d}:/" for d in string.ascii_uppercase if Path(f"{d}:/").exists()] if os.name == "nt"
                     else ["/"])
            roots = [r for r in paths.local_roots if Path(r).is_dir()] + disks
            return jsonify({"path": "", "parent": None, "dirs": roots, "videos": [], "total": len(roots)})
        target = local(raw)
        if target.is_file():
            # Chemin d'un film collé tel quel : on le prend directement, sans lire son dossier
            # (qui peut contenir des dizaines de milliers de films). Sous-titres cherchés par nom.
            folder = target.parent
            found = [t for t in TARGET_LANGUAGES if (folder / f"{target.stem}.{t}.srt").exists()]
            return jsonify({"path": str(target), "parent": str(folder), "dirs": [], "single": True,
                            "videos": [{"name": target.name, "srt": found}], "select": target.name, "total": 1})
        if not target.is_dir():
            abort(404, f"Dossier ou film introuvable : {raw}{paths.unknown_hint(raw)}")
        try:
            entries = entries_of(target)
        except PermissionError:
            abort(403, f"Accès refusé : {raw}")
        subtitles: dict[str, set[str]] = {}
        for name, is_dir in entries:
            parts = name.rsplit(".", 2)
            if not is_dir and len(parts) == 3 and parts[2].lower() == "srt":
                subtitles.setdefault(parts[0], set()).add(parts[1])
        dirs, videos = [], []
        for name, is_dir in sorted(entries, key=lambda e: e[0].lower()):
            if query and query not in name.lower():
                continue
            if is_dir:
                dirs.append(name)
            elif Path(name).suffix.lower() in VIDEO_EXTENSIONS:
                videos.append(name)
        total = len(dirs) + len(videos)
        # La page n'affiche qu'une partie d'un très gros dossier : au-delà, on filtre par le nom.
        dirs = dirs[:BROWSE_LIMIT]
        videos = [{"name": v, "srt": sorted(subtitles.get(Path(v).stem, set()))}
                  for v in videos[:BROWSE_LIMIT - len(dirs)]]
        parent = str(target.parent) if target.parent != target else ""
        return jsonify({"path": str(target), "parent": parent, "dirs": dirs, "videos": videos, "total": total})

    @app.get("/api/probe")
    def probe_film():
        video = local(request.args["path"])
        media = probe(video)
        targets = request.args.get("targets", "fr,en").split(",")
        try:
            suggested, doubt = choose_vo_track(media, targets).index, ""
        except PipelineError as e:
            suggested, doubt = None, str(e)
        work = film_workdir(cfg.work_dir, video)
        guesses = {t.index: estimate.estimate(cfg.work_dir, media.duration, estimate.transcribed(work, t.index))
                   for t in media.audio_tracks}
        return jsonify({
            "duration": media.duration,
            "tracks": [{**asdict(t), "language_name": _name(t.language)} for t in media.audio_tracks],
            "suggested": suggested, "doubt": doubt,
            "embedded": sorted(embedded_subtitles(video)),
            # Texte de l'estimation par piste et par nombre de langues traduites.
            "estimates": {i: [estimate.describe(g, n) for n in range(len(TARGET_LANGUAGES) + 1)]
                          for i, g in guesses.items()},
        })

    @app.post("/api/films")
    def start_film():
        p = localize(request.get_json())
        return jsonify(submit("film", Path(p["path"]).name, p))

    @app.post("/api/lots")
    def start_batch():
        p = localize(request.get_json())
        kind = "plan" if p.get("dry_run") else "lot"
        return jsonify(submit(kind, Path(p["folder"]).name or p["folder"], p))

    @app.get("/api/jobs")
    def list_jobs():
        return jsonify([{k: v for k, v in asdict(j).items() if k not in ("log", "params")} | {"lines": len(j.log)}
                        for j in sorted(jobs.values(), key=lambda j: -j.created)])

    @app.get("/api/jobs/<job_id>")
    def get_job(job_id: str):
        job = jobs.get(job_id) or abort(404)
        since = int(request.args.get("since", 0))
        return jsonify({**{k: v for k, v in asdict(job).items() if k != "log"}, "log": job.log[since:], "next": len(job.log)})

    @app.get("/api/review")
    def review():
        """Sous-titres d'un film, langue par langue, avec ce qui mérite un coup d'œil."""
        video = local(request.args["path"])
        folder = local(request.args["dir"]) if request.args.get("dir") else video.parent
        work = film_workdir(cfg.work_dir, video)
        briefs = sorted([*work.glob("fiche.*.json"), *work.glob("bible.*.json")])
        brief = json.loads(briefs[0].read_text(encoding="utf-8")) if briefs else None
        tracks = {}
        for path in sorted(folder.glob(f"{glob_escape(video.stem)}.*.srt")):
            language = path.name[len(video.stem) + 1:-len(".srt")]
            if "." in language:
                continue  # Film.ref.fr.srt, Film.fr.forced.srt : pas nos sous-titres, ils masqueraient Film.fr.srt
            rules = READABILITY.get(language, Readability(max_cps=20.0))
            cues = srt.parse(path.read_text(encoding="utf-8", errors="replace"))
            sidecar = work / f"doutes.{language}.json"  # écrit pour la VO seulement
            found = doubts.load(sidecar)
            corrected = edits.entries(work, language)
            # Sous-titres retirés à la main : absents du .srt, montrés quand même pour pouvoir les rétablir.
            cues += [Cue(s, e["end"], "") for s, e in corrected.items() if not e["text"]]
            tracks[language] = []
            for c in sorted(cues, key=lambda c: c.start):
                doubt = next((d for d in found if abs(d["start"] - c.start) < 0.05), {})
                edit = next((e for s, e in corrected.items() if abs(s - c.start) < edits.SAME_CUE), None)
                tracks[language].append({
                    "start": c.start, "end": c.end, "text": c.text, "cps": round(cps(c), 1),
                    "fast": cps(c) > rules.max_cps + 0.05, "dialogue": is_dialogue(c.text),
                    "long": any(len(line) > rules.max_chars_per_line for line in c.text.split("\n")),
                    "unsure": doubt.get("unsure", False), "words": doubt.get("words", []),
                    "misheard": doubts.misheard(c.text, brief) if sidecar.exists() else [],
                    "original": edit["original"] if edit else None,  # corrigé à la main : texte de la machine
                })
        # Modifications annulables, par langue de traduction (bouton « Annuler la dernière modification »).
        undoable = {language: edits.can_undo(work, language) for language in tracks if language in TARGET_LANGUAGES}
        return jsonify({"languages": tracks, "undo": undoable})

    def subtitles(p: dict) -> tuple[Path, Path, str]:
        """Le .srt d'une traduction (jamais la VO, que le relecteur ne comprend pas), et le dossier de travail."""
        p = localize(p)
        video, language = Path(p["path"]), p["language"]
        if language not in TARGET_LANGUAGES:
            abort(400, f"Langue non modifiable : {language}")
        folder = Path(p["dir"]) if p.get("dir") else video.parent
        path = folder / f"{video.stem}.{language}.srt"
        if not path.exists():
            abort(404, f"Pas de sous-titres {language} pour ce film")
        return path, film_workdir(cfg.work_dir, video), language

    def tidy(text: str, language: str) -> str:
        """Une correction suit les règles de la machine : typographie, deux lignes équilibrées.
        Sauf les paroles en italique, dont chaque ligne porte ses balises."""
        text = text.strip()
        return fit(text, READABILITY.get(language, Readability()), language) if text and "<i>" not in text else text

    @app.put("/api/cue")
    def correct_cue():
        p = request.get_json()
        path, work, language = subtitles(p)
        edits.save(path, work, language, {float(p["start"]): tidy(str(p["text"]), language)})
        return jsonify({"ok": True})

    @app.post("/api/replace")
    def replace_everywhere():
        """Sans "apply" : ce qui changerait. Avec : écrit et garde les changements."""
        p = request.get_json()
        path, work, language = subtitles(p)
        cues = srt.parse(path.read_text(encoding="utf-8-sig"))
        changes = {s: tidy(t, language) for s, t in
                   edits.replace_all(cues, str(p["find"]).strip(), str(p["replace"]).strip()).items()}
        if p.get("apply") and changes:
            edits.save(path, work, language, changes)
        return jsonify({"count": len(changes), "examples": list(changes.values())[:3]})

    @app.post("/api/restore")
    def restore_cue():
        """Traduction de la machine pour un sous-titre corrigé."""
        p = request.get_json()
        path, work, language = subtitles(p)
        return jsonify({"ok": edits.restore(path, work, language, float(p["start"]))})

    @app.post("/api/undo")
    def undo_edit():
        p = request.get_json()
        path, work, language = subtitles(p)
        return jsonify({"count": edits.undo(path, work, language)})

    return app


def glob_escape(name: str) -> str:
    return "".join(f"[{c}]" if c in "[]*?" else c for c in name)


def _name(code: str | None) -> str:
    iso = languages.normalize(code)
    return languages.english_name(iso) if iso else "inconnue"


def serve(config_path: Path | None = None, port: int = 8765, open_browser: bool = True,
          network: bool = False) -> None:
    app = create_app(config_path, network)
    url = f"http://127.0.0.1:{port}"
    print(f"Subtil : {url} (laisser cette fenêtre ouverte, Ctrl+C pour arrêter)")
    if network:
        address = lan_address()
        print(f"Depuis les autres PC du réseau local : http://{address or '<adresse de cette machine>'}:{port}")
        print("Le navigateur demande alors un mot de passe : celui choisi ici (le nom d'utilisateur ne compte pas).")
    if open_browser:
        import webbrowser

        threading.Timer(1.0, webbrowser.open, [url]).start()
    app.run(host="0.0.0.0" if network else "127.0.0.1", port=port, threaded=True)
