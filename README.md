# Subtil

> **In English.** Subtil makes French and English subtitles for films in their original language, mainly languages nobody subtitles (neither English nor the major European languages), from the `.mkv` files of a private library. Speech recognition runs locally on an NVIDIA GPU (voice separation, Qwen3-ASR or Whisper large-v3, alignment to shots); only the dialogue text is sent, with your permission, to a translation model of your choice. Windows installer without Microsoft account, Store or winget; web interface with a review screen focused on doubtful lines. Documentation is in French.

Subtil est un outil local qui produit des sous-titres français et anglais de niveau professionnel pour des films en VO qui n'en ont pas, à partir des `.mkv` d'une vidéothèque privée (lue sous Kodi, VLC, mpv...). Il vise d'abord les langues que personne ne sous-titre : ni l'anglais, ni les grandes langues européennes.

Tout tourne sur la machine par défaut. Le cloud est optionnel, étape par étape, et l'outil dit toujours ce qui sort de la machine (jamais l'audio sans accord explicite).

Usage strictement privé, sur des films dont on possède une copie légale : les sous-titres produits traduisent les dialogues d'œuvres protégées et ne sont pas destinés à être diffusés. Subtil ne lit que des fichiers déjà présents sur la machine et ne contourne aucune protection.

Le cadrage (chaîne de traitement, moteurs, normes de lisibilité, évaluation) est dans [docs/CADRAGE.md](docs/CADRAGE.md).

## État

Version de test, utilisable de bout en bout :

- séparation des voix, transcription de la VO (Qwen3-ASR et son aligneur pour 11 langues, Whisper large-v3 via Faster-Whisper-XXL pour toutes les autres), découpage et calage sur les plans ;
- fiche du film (personnages, tu/vous, glossaire, chansons) et traductions depuis la VO, avec boucle de condensation des sous-titres trop rapides ;
- règles propres aux écritures sans espaces (chinois, japonais, thaï...) et de droite à gauche ;
- traitement par lot, interface web avec relecture ciblée, version bilingue `.ass` en option.

Un film de 2 heures prend environ 50 minutes sur une carte récente haut de gamme, et 0,25 $ de traduction en français et en anglais.

## Utilisation

```powershell
uv run subtil ui                                    # interface dans le navigateur (127.0.0.1:8765)
uv run subtil ui --reseau                           # ouverte aux autres PC du réseau local, avec mot de passe
uv run subtil probe "Film.mkv"                      # liste les pistes audio
uv run subtil run "Film.mkv"                        # Film.<langue VO>.srt à côté du film
uv run subtil run "Film.mkv" --track 1 --language it --to fr --to en --allow-cloud-text
uv run subtil translate-srt "Film.it.srt" --from it --to fr   # traduire un SRT existant
uv run subtil batch "D:\Films" --to fr --to en --dry-run      # ce que ferait un lot, sans rien calculer
uv run subtil batch "D:\Films" --to fr --to en --allow-cloud-text --recursive
uv run subtil eval --label essai                    # mesure sur votre corpus (voir eval/corpus.example.toml)
```

Les étapes déjà faites (extraction, séparation, détection de la parole, transcription, plans, fiche du film) sont gardées dans le dossier de travail : relancer `run` ne refait que ce qui manque (`--force` pour tout refaire).

Le traitement par lot saute les films qui ont déjà les sous-titres demandés (`.srt` à côté du film ou piste intégrée complète) et choisit seul la piste VO : piste marquée originale, sinon la langue qui n'est ni un doublage du marché (`[batch] dub_languages`, le français par défaut) ni une langue d'arrivée. Une piste sans étiquette de langue est identifiée par Whisper sur trois passages de 20 s (deux sur trois doivent concorder), y compris en `--dry-run`. Dans le doute, le film est mis de côté avec la liste de ses pistes, à reprendre avec `subtil run --track N`. Un rapport `lot-<date>.json` est écrit dans le dossier de travail.

Avec `--allow-cloud-images` (ou `[cloud] allow_images = true`), trois images clés par scène sont décrites par le modèle (lieu, personnages à l'écran, objets, textes visibles, ambiance) et ajoutées aux scènes de la fiche du film, ce que le traducteur ne pourrait pas deviner du seul dialogue. Ce sont alors des images du film qui sortent de la machine : autorisation distincte, désactivée par défaut.

La traduction envoie **le texte des dialogues, jamais l'audio**, au service choisi dans `[translate]`. Rien ne part sans `--allow-cloud-text` ou `[cloud] allow_text = true`. La fiche du film (`fiche.<langue>.json` dans le dossier de travail) se relit et se corrige avant de relancer la traduction.

## Carte graphique dans une autre machine

Quand le PC de l'utilisateur n'a pas de carte NVIDIA, Subtil s'installe sur la machine qui en a une (souvent une machine virtuelle avec la carte attribuée en « passthrough », les films sur un partage du réseau) et s'utilise depuis le navigateur des autres PC : `subtil ui --reseau` (ou `Subtil-reseau.cmd`, ou `[interface] network = true`).

- Seules les adresses non publiques entrent (réseau privé, lien local, CGNAT de Tailscale), et toutes demandent le mot de passe `SUBTIL_PASSWORD` (choisi au premier lancement, gardé dans `.env`). Authentification HTTP Basic sans chiffrement : à réserver au réseau de la maison.
- En mode local, le serveur refuse tout autre nom d'hôte que `127.0.0.1` et `localhost` (protection contre le « DNS rebinding »).
- Les chemins copiés sur un autre PC (`\\nas\films\Film.mkv`, `Z:\Film.mkv`) sont traduits par `[interface.paths]`. Sous Linux, les partages SMB montés (`//nas/films` sur `/mnt/films`, lus dans `/proc/mounts`) sont reconnus sans réglage.
- Windows demande d'autoriser Python dans son pare-feu au premier lancement : accepter pour les réseaux privés.
- Version Linux de l'installeur : à faire.

## Installation rapide (Windows)

Double-cliquer sur `installer.cmd`, puis lancer l'interface avec `Subtil.cmd`. Tout est rangé dans `C:\subtil`.
Mode d'emploi : [LISEZ-MOI.txt](LISEZ-MOI.txt), seul document livré dans l'archive.

## Installation manuelle (Windows)

Prérequis : un pilote NVIDIA récent (PyTorch en CUDA 13), [uv](https://github.com/astral-sh/uv/releases) et [FFmpeg](https://github.com/GyanD/codexffmpeg/releases) dans le PATH. L'installeur (`scripts/install.ps1`) les télécharge depuis ces pages, à des versions fixées et vérifiées par SHA-256, sans winget ni Microsoft Store : les utilisateurs visés (traitement local par souci de confidentialité) n'ont souvent pas de compte Microsoft, et Windows LTSC n'a pas le Store.

Dans le dossier du projet :

```powershell
uv sync --extra gpu
copy config.example.toml subtil.toml
uv run subtil doctor
```

`uv` installe lui-même Python 3.12 et PyTorch. Inutile d'installer le CUDA Toolkit. Au premier lancement, les modèles (environ 6 Go) sont téléchargés dans `paths.hf_home`.

**Chemin sans accent obligatoire pour l'environnement Python.** Certaines bibliothèques en C (dont `nagisa`, chargé par l'aligneur Qwen) ne savent pas lire leurs fichiers sous Windows si le chemin contient un accent (`C:\Users\Hélène\...`). Si le dossier du projet est dans un tel chemin, placer l'environnement ailleurs avant `uv sync` (et garder la variable pour `uv run`) :

```powershell
$env:UV_PROJECT_ENVIRONMENT = "C:\subtil\venv"
```

`subtil doctor` signale le problème.

## Configuration

- `subtil.toml` : moteurs, modèles, normes, dossiers (modèle : `config.example.toml`).
- Clés API : variables d'environnement ou fichier `.env` (`OPENROUTER_API_KEY=...`), jamais dans le TOML.
- Aucun modèle de traduction par défaut : le choisir dans `[translate] model`.

## Développement

```powershell
uv run pytest
```

## Licence

Code sous licence MIT (voir [LICENSE](LICENSE)). Les outils et modèles que Subtil télécharge gardent leur propre licence : Faster-Whisper-XXL, FFmpeg, uv, PyTorch, Qwen3-ASR, Whisper et le modèle de séparation des voix sont récupérés depuis leurs pages officielles, jamais redistribués avec Subtil.
