# Cadrage - Subtil

## Objectif

Produire, entièrement en local par défaut, des sous-titres `.fr.srt` et `.en.srt` de niveau professionnel pour des films en VO de n'importe quelle langue couverte par les modèles, à partir des `.mkv` d'une vidéothèque privée (lue sous Kodi, VLC, mpv...). L'outil vise en priorité les langues pour lesquelles on ne trouve pas de sous-titres : ni l'anglais, ni les grandes langues européennes. Usage strictement privé, sur des films dont on possède une copie légale. Machine visée : Windows 10 ou 11 avec une carte NVIDIA de 12 Go (RTX 3060 ou mieux). Le temps de calcul n'est pas une contrainte.

Ce que l'outil apporte par rapport à Subtitle Edit : contexte du film entier pour la traduction, boucle de condensation qui corrige (et pas seulement signale) les sous-titres trop rapides, calage sur les plans, comparaison de moteurs, traitement par lot, relecture ciblée sur ce qui est douteux.

## Chaîne de traitement

Chaque étape lit et écrit des fichiers dans un dossier de travail par film, rangé dans un dossier central. Une étape déjà faite n'est pas refaite (reprise après plantage, relance d'une seule étape, comparaison de moteurs sur la même entrée).

| # | Étape | Entrée | Sortie | Local / cloud |
|---|-------|--------|--------|---------------|
| 1 | `probe` | `.mkv` | pistes, langues, canaux, délais | local |
| 2 | `audio` | `.mkv` + piste choisie | WAV (canal central si 5.1/7.1, délai de piste compensé) | local |
| 3 | `separation` | piste audio | voix isolées de la musique et des effets (MelBand RoFormer), mono 16 kHz | local |
| 4 | `vad` | voix | zones de parole, qui servent à placer les coupes (rien n'est écarté) | local |
| 5 | `stt` | voix + zones | transcription à mots horodatés, avec leur probabilité | local |
| 6 | `retime` | transcription | horaires des mots vérifiés (garde-fou contre les dérives de l'aligneur) | local |
| 7 | `segment` | transcription | découpage en sous-titres (42 car. x 2 lignes), génériques et hésitations inventés retirés | local |
| 8 | `shots` | `.mkv` | changements de plan (FFmpeg scdet) | local |
| 9 | `timing` | sous-titres + plans | durées min/max, écart minimal, accroche aux plans | local |
| 10 | `brief` | sous-titres VO | fiche du film : personnages, tu/vous, glossaire, corrections de la transcription, notes par scène, chansons | cloud (texte), en option |
| 11 | `visuals` | images clés | description des scènes ajoutée à la fiche | cloud (images), en option |
| 12 | `translate` | sous-titres VO + fiche | traductions, toujours depuis la VO (jamais le français depuis l'anglais) | cloud (texte), en option |
| 13 | `condense` | traductions | sous-titres lisibles (mesure, réécriture plus courte, nouvelle mesure) | même moteur que 12 |
| 14 | `export` | sous-titres | `Film.<langue VO>.srt`, `Film.fr.srt`, `Film.en.srt` à côté du `.mkv`, et en option `Film.fr.bilingue.ass` | local |

Le format pivot est un JSON de « cues » (début, fin, texte, mots, métadonnées de qualité) que toutes les étapes partagent. Le SRT n'est produit qu'à la fin.

## Moteurs interchangeables

- Transcription : un protocole `SttEngine` ; chaque moteur déclare les langues qu'il couvre, et la configuration donne une liste ordonnée (`[stt] engines`). L'outil prend le premier qui couvre la langue de la VO.
- Texte (fiche, traduction, condensation, description d'images) : toute API compatible OpenAI (OpenRouter, Ollama Cloud, Ollama ou llama.cpp en local).
- La langue vient de l'étiquette de piste du MKV ; une piste sans étiquette est identifiée par Whisper sur trois passages de 20 s (deux sur trois doivent concorder).
- Chaque envoi hors de la machine a son autorisation (`allow_text`, `allow_images`, `allow_audio`), désactivée par défaut. L'interface et la CLI disent ce qui va sortir.

## Modèles

- **Qwen3-ASR 1.7B + Qwen3-ForcedAligner 0.6B** (paquet `qwen-asr`) pour les 11 langues de l'aligneur : chinois, anglais, cantonais, français, allemand, italien, japonais, coréen, portugais, russe, espagnol.
- **Whisper large-v3 via Faster-Whisper-XXL** (le moteur de Subtitle Edit) pour toutes les autres langues de Whisper.
- **Traduction** : Claude Haiku 5.5 via OpenRouter, meilleur rapport qualité/prix mesuré sur le corpus (environ 0,25 $ pour un film de 2 heures traduit en français et en anglais). Un modèle local (Index-Translate 9B sous Ollama) reste fluide mais respecte mal les longueurs imposées : secours possible pour un mode tout local.

Les modèles se re-choisissent par une mesure sur le corpus, jamais sur un seul extrait.

## Normes de lisibilité (paramétrables)

| Règle | FR | EN |
|-------|----|----|
| Caractères par ligne | 42 | 42 |
| Lignes | 2 | 2 |
| Vitesse de lecture (adultes) | 17 car./s (tolérance 20) | 20 car./s |
| Durée | 833 ms à 7 s | idem |
| Écart minimal | 2 images (83 ms à 24 i/s) | idem |

Espaces et ponctuation comptés. Typographie FR : espace insécable avant `; : ! ?`, guillemets « ». Les langues écrites sans espaces (chinois, japonais, thaï, lao, birman, khmer) et les écritures de droite à gauche sont prises en compte dans le découpage, la largeur des lignes et la relecture.

## Configuration

- `subtil.toml` (exemple commenté : `config.example.toml`) : moteurs, modèles, normes, dossiers, autorisations d'envoi, interface.
- Clés API et mot de passe de l'interface uniquement dans des variables d'environnement ou un fichier `.env` non versionné, jamais dans le TOML.
- Dossier de travail central (`paths.work_dir`), un sous-dossier par film (`<nom du film>-<empreinte du chemin>`). La vidéothèque ne reçoit que les sous-titres.

## Environnement Python et CUDA sous Windows

- **uv** pour tout : version de Python, environnement virtuel, verrouillage (`uv.lock`).
- **Python 3.12** (épinglé dans `.python-version`).
- **PyTorch en CUDA 13** via l'index PyTorch déclaré dans `pyproject.toml`. Seul prérequis système : un pilote NVIDIA récent. Pas besoin du CUDA Toolkit.
- **Installeur** (`installer.cmd`, `scripts/install.ps1`) : télécharge uv, FFmpeg et Faster-Whisper-XXL depuis leurs pages GitHub officielles, à des versions fixées et vérifiées par SHA-256, sans compte Microsoft, Microsoft Store ni winget. Tout est rangé dans `C:\subtil`, rien n'est ajouté aux réglages de Windows.
- Modèles Hugging Face dans un cache configurable (`HF_HOME`).

## Interface

- CLI `subtil` (Typer) : `doctor`, `probe`, `run`, `batch`, `translate-srt`, `eval`, `ui`.
- Interface web locale (`subtil ui`, Flask) : onglets Film, Dossier, Tâches, Relecture. La relecture montre ce que Subtil sait douteux (mots peu sûrs, noms probablement mal entendus, traductions trop rapides ou trop longues) ; les corrections sont annulables et gardées si le film est retraité.
- Par défaut l'interface n'écoute que sur 127.0.0.1. Avec `--reseau`, elle s'ouvre au réseau local derrière un mot de passe, pour une carte graphique installée dans une autre machine.

## Évaluation

`subtil eval` mesure chaque évolution sur un corpus personnel (`eval/corpus.toml`, non versionné ; exemple dans `eval/corpus.example.toml`) : films dont le MKV contient des sous-titres texte complets dans la langue de la VO, qui servent de référence. Mesures : erreurs sur les mots, répliques manquées, sous-titres trop brefs ou trop rapides, écart des débuts avec les sous-titres professionnels, et chrF des traductions.

## Pistes

- Version Linux de l'installeur.
- Tirets de dialogue par diarisation (expérimental, `[speakers]`).
- Intégration des sous-titres dans le MKV.
