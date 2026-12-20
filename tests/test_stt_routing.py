from dataclasses import dataclass

import pytest

from subtil.stt.base import pick_engine


@dataclass
class FakeEngine:
    name: str
    languages: frozenset[str]
    sends: frozenset[str] = frozenset()

    def transcribe(self, audio, speech, language):
        raise NotImplementedError


def test_pick_engine_takes_first_engine_covering_language():
    qwen = FakeEngine("qwen3-asr", frozenset({"it", "fr"}))
    whisper = FakeEngine("faster-whisper", frozenset({"it", "fr", "sv"}))
    assert pick_engine([qwen, whisper], "it") is qwen
    assert pick_engine([qwen, whisper], "sv") is whisper


def test_pick_engine_fails_when_no_engine_covers_language():
    with pytest.raises(LookupError, match="sv"):
        pick_engine([FakeEngine("qwen3-asr", frozenset({"it"}))], "sv")
