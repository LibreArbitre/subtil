from subtil.evaluation.metrics import align, clean_reference, normalize, score
from subtil.export import srt
from subtil.models import Cue, Word


def test_clean_reference_strips_hearing_impaired_annotations():
    text = "<i>JOHN: Get out!</i>\n[door slams] (panting) - Now!\n♪ la la la ♪"
    assert normalize(clean_reference(text)) == ["get", "out", "now"]


def test_normalize_handles_apostrophes_and_punctuation():
    assert normalize("Don’t... You're twenty-one, OK?") == ["don't", "you're", "twenty", "one", "ok"]


def test_align_counts_substitutions_deletions_insertions():
    pairs = align(["a", "b", "c", "d"], ["a", "x", "c", "d", "e"]).pairs
    assert pairs == [(0, 0), (1, 1), (2, 2), (3, 3), (None, 4)]


def test_score_measures_text_misses_and_timing():
    reference = [Cue(10.0, 12.0, "Hello there."), Cue(20.0, 22.0, "[music]"), Cue(30.0, 32.0, "Goodbye now."),
                 Cue(40.0, 41.0, "Never said.")]
    words = [Word(10.2, 10.5, "Hello"), Word(10.5, 10.9, "there."), Word(29.6, 30.0, "Goodbye"), Word(30.1, 30.3, "now")]
    s = score(reference, words)
    assert (s.ref_words, s.errors, s.ref_cues, s.missed_cues) == (6, 2, 3, 1)
    assert [round(o, 2) for o in s.offsets] == [0.2, -0.4]


def test_timing_ignores_cues_whose_opening_words_are_not_found_together():
    # « You » est apparié au « you » de la réplique précédente : pas un écart de calage fiable.
    reference = [Cue(1.0, 2.0, "Thank you."), Cue(8.0, 9.0, "You idiot.")]
    words = [Word(1.0, 1.3, "Thank"), Word(1.3, 1.5, "you."), Word(8.0, 8.4, "Pew"), Word(8.4, 8.8, "eat")]
    assert [round(o, 2) for o in score(reference, words).offsets] == [0.0]


def test_parse_srt_roundtrip():
    cues = [Cue(1.0, 2.5, "Ciao."), Cue(3.0, 5.0, "Come stai?\nBene.")]
    parsed = srt.parse(srt.render(cues))
    assert [(c.start, c.end, c.text) for c in parsed] == [(c.start, c.end, c.text) for c in cues]
