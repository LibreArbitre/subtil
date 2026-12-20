# Subtil

[English](README.md) · **Français**

Subtil écrit des sous-titres français et anglais pour les films qui n'en ont pas, à partir des `.mkv` d'une vidéothèque privée, surtout dans des langues pour lesquelles on ne trouve aucun sous-titre (des films danois ou thaïs, par exemple). La reconnaissance de la parole tourne sur votre carte NVIDIA ; seul le texte des dialogues part vers un modèle de traduction, et seulement si vous l'autorisez.

![Écran de relecture : VO japonaise, traductions anglaise et française côte à côte, avec en couleur les sous-titres qui méritent un coup d'œil](docs/images/relecture.png)

<sub>L'écran de relecture, sur un film de démonstration inventé pour ces captures.</sub>

## Ce que Subtil ajoute à Whisper

Whisper donne une transcription. Subtil en fait des sous-titres qu'on peut regarder : des lignes assez courtes pour être lues, calées sur la parole et sur les changements de plan, traduites en tenant compte de tout le film. Il traite un film ou un dossier entier, puis vous indique les quelques pour cent de sous-titres à vérifier à la main.

Ce qui sort, à côté de chaque film :

- `Film.<langue de la VO>.srt`, la transcription de la VO ;
- `Film.fr.srt` et `Film.en.srt`, traduits depuis la VO, jamais le français depuis l'anglais ;
- en option `Film.fr.bilingue.ass`, la VO en haut de l'image et la traduction en bas, que Kodi, VLC et mpv lisent comme n'importe quel sous-titre.

Sur une carte récente haut de gamme, un film danois de deux heures prend environ 50 minutes de bout en bout, plus 0,25 $ de traduction pour les deux langues.

## Comment ça marche

```mermaid
flowchart LR
    A[".mkv"] --> B["Piste de la VO<br/>(jamais un doublage)"]
    B --> C["Séparation des voix<br/>MelBand RoFormer"]
    C --> D["Reconnaissance de la parole<br/>Qwen3-ASR ou Whisper large-v3"]
    D --> E["Découpage<br/>calé sur les plans"]
    E --> F["Fiche du film<br/>personnages, tu/vous, glossaire"]
    F --> G["Traduction<br/>+ condensation"]
    G --> H["Fichiers .srt"]
    classDef cloud fill:#fff4d6,stroke:#c9a227,color:#222
    class F,G cloud
```

Tout tourne en local sauf les deux étapes en couleur, qui appellent le modèle de texte de votre choix (OpenRouter, Ollama Cloud, ou Ollama sur votre propre machine).

Qwen3-ASR et son aligneur traitent les onze langues qu'ils couvrent (anglais, allemand, cantonais, chinois, coréen, espagnol, français, italien, japonais, portugais, russe) ; Whisper large-v3, via Faster-Whisper-XXL, traite toutes les autres langues de Whisper. La fiche du film est rédigée une fois à partir de toute la transcription (personnages, qui tutoie ou vouvoie qui, noms qui reviennent, mots probablement mal entendus, chansons) et accompagne chaque lot de traduction.

Ce que le schéma ne montre pas :

- Ce que Whisper a tendance à inventer est retiré : faux génériques (« Sous-titres réalisés par… » dans une douzaine de langues), hésitations, mots qui tournent en boucle sur un silence, mots égarés dans une autre écriture.
- Les traductions trop rapides à lire sont réécrites plus courtes et mesurées à nouveau, jusqu'à 17 caractères par seconde en français et 20 en anglais.
- Les écritures sans espaces (chinois, japonais, thaï, lao, birman, khmer) et celles de droite à gauche (arabe, hébreu, persan) ont leurs propres règles de découpage, de largeur de ligne et de relecture.

## L'interface

`subtil ui` ouvre une page web locale à quatre onglets.

![Onglet Film : pistes audio d'un film, la piste de la VO proposée et le doublage français laissé de côté](docs/images/film.png)

**Film.** On colle un chemin ou on navigue jusqu'au film. Subtil propose la piste de la VO (ici la japonaise, pas le doublage français), estime la durée et le coût, et demande ce qui a le droit de sortir de la machine.

![Onglet Dossier : plan pour un dossier de films, ceux qui ont déjà leurs sous-titres et la piste qui servira pour les autres](docs/images/dossier.png)

**Dossier.** « Voir le plan » montre ce qui arriverait à chaque film sans rien calculer : déjà sous-titré, à faire (avec la piste retenue), ou mis de côté quand la langue de la VO est incertaine. « Lancer le lot » traite ensuite le dossier, un film après l'autre.

**Tâches** affiche le journal de chaque traitement, en direct. **Relecture** (première capture) met la VO et les traductions côte à côte. « Seulement ce qui est à revoir » ne garde que la transcription incertaine, les noms que la fiche juge mal entendus, et les traductions trop rapides ou trop longues. Un clic sur une ligne pour la corriger : le `.srt` est mis à jour aussitôt, chaque modification s'annule, et les corrections sont gardées si le film est retraité.

## Ce qui sort de la machine

| | Envoyé | Quand |
|---|---|---|
| Audio et vidéo | jamais | |
| Texte des dialogues | au service de traduction réglé dans `[translate]` | seulement si la case est cochée (ou avec `--allow-cloud-text`) |
| Images clés, 3 par scène, réduites | au même service, pour décrire les scènes | seulement si cette autre case est cochée (`--allow-cloud-images`) |

Sans clé de traduction, Subtil produit quand même les sous-titres dans la langue de la VO. Branché sur un Ollama local, rien ne sort de la machine.

## Ce qu'il faut

- Windows 10 ou 11, versions LTSC comprises.
- Une carte NVIDIA de 12 Go (RTX 3060 ou mieux) avec un pilote récent, pris sur nvidia.com.
- Environ 20 Go libres.
- Pour la traduction, une clé d'API compatible OpenAI. Sur le corpus d'évaluation, Claude Haiku 5.5 via OpenRouter a donné la meilleure qualité pour son prix.
- Ni compte Microsoft, ni Microsoft Store, ni winget.

## Installation

1. Télécharger le dépôt (**Code › Download ZIP**) et le décompresser, de préférence dans un dossier sans accent (par exemple `C:\subtil\app`).
2. Double-cliquer sur `installer.cmd`. Il télécharge uv, FFmpeg et Faster-Whisper-XXL depuis leurs pages GitHub officielles, à des versions fixées et vérifiées par leur empreinte SHA-256, puis Python, PyTorch et les bibliothèques. Compter de 20 à 40 minutes. Tout est rangé dans `C:\subtil`, rien n'est ajouté aux réglages de Windows.
3. Double-cliquer sur `Subtil.cmd` : le navigateur s'ouvre sur l'interface. Au premier film, les modèles se téléchargent (plusieurs Go).

[LISEZ-MOI.txt](LISEZ-MOI.txt) est le mode d'emploi livré dans le téléchargement.

### Carte graphique dans une autre machine

Si le PC de tous les jours n'a pas de carte NVIDIA mais qu'une autre machine du réseau en a une (une machine virtuelle avec la carte en « passthrough », par exemple), y installer Subtil et lancer `Subtil-reseau.cmd` (ou `subtil ui --reseau`). Ouvrir l'adresse affichée depuis n'importe quel PC du réseau et donner le mot de passe choisi au premier lancement.

- Seules les adresses non publiques entrent (réseaux privés, lien local, plage CGNAT de Tailscale), et toutes demandent le mot de passe.
- Les chemins copiés sur un autre PC (`\\nas\films\Film.mkv`, `Z:\Film.mkv`) sont traduits par `[interface.paths]` ; sous Linux, les partages SMB montés sont reconnus sans réglage.
- Authentification HTTP Basic sans chiffrement : à réserver au réseau de la maison.

### Installation manuelle

Avec un pilote NVIDIA récent, [uv](https://github.com/astral-sh/uv/releases) et [FFmpeg](https://github.com/GyanD/codexffmpeg/releases) dans le PATH :

```powershell
uv sync --extra gpu
copy config.example.toml subtil.toml
uv run subtil doctor
```

uv installe lui-même Python 3.12 et PyTorch (CUDA 13) ; inutile d'installer le CUDA Toolkit. Certaines bibliothèques en C de l'aligneur Qwen ne savent pas lire un chemin qui contient un accent (`C:\Users\Hélène\...`) : dans ce cas, poser `$env:UV_PROJECT_ENVIRONMENT = "C:\subtil\venv"` avant `uv sync` et le garder pour `uv run`. `subtil doctor` signale le problème.

## En ligne de commande

```powershell
uv run subtil ui                                    # interface web (127.0.0.1:8765)
uv run subtil ui --reseau                           # ouverte au réseau local, avec mot de passe
uv run subtil probe "Film.mkv"                      # liste les pistes audio
uv run subtil run "Film.mkv"                        # Film.<langue VO>.srt à côté du film
uv run subtil run "Film.mkv" --track 1 --language it --to fr --to en --allow-cloud-text
uv run subtil translate-srt "Film.it.srt" --from it --to fr   # traduire un SRT existant
uv run subtil batch "D:\Films" --to fr --to en --dry-run      # ce que ferait un lot, sans rien calculer
uv run subtil batch "D:\Films" --to fr --to en --allow-cloud-text --recursive
uv run subtil eval --label essai                    # mesure sur votre corpus (voir eval/corpus.example.toml)
```

Chaque étape est gardée dans le dossier de travail : relancer un film ne refait que ce qui manque (`--force` pour tout refaire). Dans un lot, une piste sans étiquette de langue est identifiée par Whisper sur trois passages de 20 secondes, dont deux doivent concorder ; dans le doute, le film est mis de côté avec la liste de ses pistes, à reprendre avec `subtil run --track N`.

## Configuration

`subtil.toml`, copié depuis [config.example.toml](config.example.toml), qui est commenté : moteurs, modèles, normes de lisibilité, dossiers, ce qui a le droit de sortir, interface. Les clés API et le mot de passe de l'interface vont uniquement dans des variables d'environnement ou un fichier `.env`, jamais dans le TOML. Pas de modèle de traduction par défaut : le choisir dans `[translate] model`.

Les notes de conception (chaîne de traitement, moteurs, normes de lisibilité, évaluation) sont dans [docs/CADRAGE.md](docs/CADRAGE.md).

## État

Version de test. Il a traité à ce jour un film danois complet et des épisodes entiers en norvégien et en japonais, et l'anglais est mesuré sur un corpus de 22 films. Les règles propres au thaï, à l'arabe, au coréen et aux autres écritures non latines sont couvertes par des tests mais pas encore essayées sur un vrai son. Les tirets de dialogue (deux personnages dans un même sous-titre) sont expérimentaux. L'installeur n'existe pour l'instant que pour Windows.

## Usage privé

Subtil est fait pour des films dont vous possédez une copie légale. Les sous-titres produits traduisent les dialogues d'œuvres protégées et ne sont pas destinés à être partagés. Il ne lit que des fichiers vidéo déjà présents sur la machine et ne contourne aucune protection.

## Licence

MIT, voir [LICENSE](LICENSE). Les outils et modèles que Subtil télécharge gardent leur propre licence : Faster-Whisper-XXL, FFmpeg, uv, PyTorch, Qwen3-ASR, Whisper et le modèle de séparation des voix sont récupérés depuis leurs pages officielles, jamais redistribués avec Subtil.
