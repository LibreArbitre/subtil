from subtil.models import Word
from subtil.segment import Rules, segment
from subtil.speakers import assign, parse_dump
from subtil.translate import Readability, fit, is_dialogue


def spoken(*specs: tuple[float, float, str, str]) -> list[Word]:
    return [Word(s, e, t, speaker=who) for s, e, t, who in specs]


def test_parse_xxl_diarization_dump():
    text = "[ 00:00:00.012 -->  00:00:37.992] A SPEAKER_00\n[ 00:01:39.992 -->  00:01:48.992] E SPEAKER_01\n"
    assert parse_dump(text) == [(0.012, 37.992, "SPEAKER_00"), (99.992, 108.992, "SPEAKER_01")]


def test_each_word_gets_the_speaker_who_covers_it_most():
    words = [Word(0.0, 0.5, "What?"), Word(0.6, 1.0, "Xavier."), Word(5.0, 5.4, "Hmm.")]
    turns = [(0.0, 0.55, "A"), (0.55, 1.2, "B")]
    assert [w.speaker for w in assign(words, turns)] == ["A", "B", None]


def test_two_short_lines_from_two_characters_become_a_dialogue_with_dashes():
    ws = spoken((0.0, 0.3, "What?", "A"), (0.5, 0.8, "It's", "B"), (0.8, 1.3, "Xavier.", "B"),
                (6.0, 7.0, "Okay.", "A"))
    cues = segment(ws, Rules(min_gap=0.08))
    assert cues[0].text == "- What?\n- It's Xavier."


def test_a_change_of_speaker_after_a_short_silence_closes_the_subtitle():
    ws = spoken((0.0, 0.9, "Wait", "A"), (1.0, 1.6, "for", "A"), (1.7, 2.6, "me", "A"),
                (3.0, 3.6, "never", "B"), (3.7, 4.5, "again", "B"))
    texts = [c.text for c in segment(ws, Rules(min_gap=0.08, max_cps=99))]
    assert texts == ["Wait for me", "never again"]


def test_a_speaker_flip_in_the_middle_of_a_sentence_is_ignored():
    ws = spoken((0.0, 0.9, "Wait", "A"), (0.95, 1.6, "for", "B"), (1.65, 2.6, "me.", "A"))
    assert [c.text for c in segment(ws, Rules(min_gap=0.08, max_cps=99))] == ["Wait for me."]


def test_translated_dialogue_keeps_one_line_per_character():
    assert is_dialogue("- Quoi ? / - C'est Xavier.")
    assert fit("- Quoi? / - C'est Xavier.", Readability(), "fr") == "- Quoi ?\n- C'est Xavier."
    assert not is_dialogue("Je ne sais pas - enfin si.")
