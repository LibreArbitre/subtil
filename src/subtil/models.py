"""Format pivot partagé par toutes les étapes. Les temps sont en secondes."""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class AudioTrack:
    index: int  # rang parmi les pistes audio, pour `-map 0:a:N`
    stream_index: int
    codec: str
    channels: int
    channel_layout: str | None
    language: str | None  # étiquette du MKV, souvent absente ou fausse
    title: str | None
    default: bool
    start_time: float  # délai de la piste dans le MKV
    original: bool = False  # marquée « langue originale » dans le MKV (rare, mais décisif)


@dataclass
class Word:
    start: float
    end: float
    text: str
    confidence: float | None = None
    speaker: str | None = None  # renseigné par la diarisation, si elle est active


@dataclass
class Cue:
    start: float
    end: float
    text: str  # lignes séparées par "\n"
    words: list[Word] = field(default_factory=list)


@dataclass
class Transcript:
    language: str  # code ISO 639-1
    engine: str
    cues: list[Cue] = field(default_factory=list)

    def save(self, path: Path) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "Transcript":
        data = json.loads(path.read_text(encoding="utf-8"))
        cues = [Cue(c["start"], c["end"], c["text"], [Word(**w) for w in c["words"]]) for c in data["cues"]]
        return cls(data["language"], data["engine"], cues)

    def words(self) -> list[Word]:
        return [w for cue in self.cues for w in cue.words]
