import pytest

from subtil.language_id import majority
from subtil.media.probe import MediaInfo
from subtil.models import AudioTrack
from subtil.pipeline import PipelineError, choose_vo_track


def track(index: int, language: str | None, channels: int = 6, title: str | None = None,
          original: bool = False) -> AudioTrack:
    return AudioTrack(index, index + 1, "ac3", channels, None, language, title, index == 0, 0.0, original)


def media(*tracks: AudioTrack) -> MediaInfo:
    return MediaInfo(5400.0, 0.0, 24.0, list(tracks))


TARGETS = ["fr", "en"]


def test_italian_film_with_french_dub_keeps_italian():
    assert choose_vo_track(media(track(0, "fre"), track(1, "ita")), TARGETS).index == 1


def test_english_film_with_french_dub_keeps_english_even_if_english_is_a_target():
    assert choose_vo_track(media(track(0, "fre"), track(1, "eng")), TARGETS).index == 1


def test_international_edition_prefers_the_language_that_is_not_a_target():
    tracks = media(track(0, "fre"), track(1, "eng"), track(2, "ita"))
    assert choose_vo_track(tracks, TARGETS).index == 2


def test_track_flagged_original_wins_and_commentary_is_ignored():
    tracks = media(track(0, "eng", title="Director's commentary"), track(1, "jpn"), track(2, "kor", original=True))
    assert choose_vo_track(tracks, TARGETS).index == 2


def test_same_language_twice_takes_the_richest_mix():
    assert choose_vo_track(media(track(0, "fre"), track(1, "ita", 2), track(2, "ita", 6)), TARGETS).index == 2


def test_a_single_track_in_a_dub_language_is_never_assumed_to_be_the_vo():
    with pytest.raises(PipelineError, match="VO ou doublage"):
        choose_vo_track(media(track(0, "fre")), TARGETS)
    assert choose_vo_track(media(track(0, "ita")), TARGETS).index == 0


def test_language_detection_needs_two_samples_out_of_three_to_agree():
    assert majority(["it", "it", "en"]) == "it"  # une chanson en anglais ne suffit pas à tromper
    assert majority(["sv", None, "sv"]) == "sv"  # un passage sans parole ne compte pas
    assert majority(["it", "en", "fr"]) is None
    assert majority([None, None, "da"]) is None


def test_genuine_doubt_is_reported_not_guessed():
    with pytest.raises(PipelineError, match="incertaine"):
        choose_vo_track(media(track(0, "jpn"), track(1, "kor")), TARGETS)
