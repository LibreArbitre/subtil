from subtil.models import Word
from subtil.retime import repair_timestamps


def test_collapsed_words_are_spread_over_detected_speech():
    words = [Word(0.0, 0.0, "Get"), Word(0.0, 0.0, "off"), Word(0.0, 0.0, "me!"), Word(9.0, 9.4, "Now.")]
    zones = [(2.0, 3.0), (5.0, 6.0), (9.0, 9.5)]
    fixed = repair_timestamps(words, zones, lo=0.0, hi=10.0)
    starts = [round(w.start, 2) for w in fixed[:3]]
    assert starts == sorted(starts) and 2.0 <= starts[0] and fixed[2].end <= 6.0  # dans la parole, avant « Now. »
    assert (fixed[3].start, fixed[3].end) == (9.0, 9.4)  # mot bien placé : intact
    assert words[0].start == 0.0  # l'entrée n'est pas modifiée


def test_stretched_word_keeps_start_and_ends_with_its_speech_zone():
    fixed = repair_timestamps([Word(10.0, 17.0, "One,")], [(9.8, 10.6)], lo=0.0, hi=30.0)
    assert (fixed[0].start, fixed[0].end) == (10.0, 10.6)


def test_word_going_back_in_time_is_replaced_between_its_neighbours():
    words = [Word(375.1, 376.3, "it!"), Word(373.6, 373.6, "Did"), Word(374.8, 375.2, "you"), Word(376.8, 377.0, "go?")]
    fixed = repair_timestamps(words, [(374.8, 377.9)], lo=358.0, hi=378.0)
    times = [t for w in fixed for t in (w.start, w.end)]
    assert times == sorted(times)
    assert fixed[1].start >= 376.3 and fixed[2].end <= 376.8


def test_output_is_always_in_order_even_when_the_right_anchor_is_early():
    # Cas réel (un film anglais) : mots collés suivis d'un mot qui recule.
    words = [Word(373.33, 373.57, "of"), Word(376.27, 376.27, "this!"), Word(376.27, 376.27, "Get"),
             Word(373.57, 373.65, "Did"), Word(374.8, 375.25, "you"), Word(376.85, 377.01, "here?")]
    fixed = repair_timestamps(words, [(374.8, 377.9)], lo=358.0, hi=378.0)
    times = [t for w in fixed for t in (w.start, w.end)]
    assert times == sorted(times)


def test_collapsed_run_without_speech_is_spread_up_to_chunk_end():
    words = [Word(1.0, 1.5, "Hey"), Word(1.5, 1.5, "you")]
    fixed = repair_timestamps(words, [], lo=0.0, hi=2.5)
    assert (fixed[1].start, fixed[1].end) == (1.5, 2.5)
