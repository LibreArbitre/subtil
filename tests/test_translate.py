import pytest

from subtil.evaluation.translation import chrf
from subtil.models import Cue
from subtil.translate import Readability, budget, french_typography, parse_json_array, wrap_text

NBSP = " "


def test_french_typography_adds_non_breaking_spaces_and_guillemets():
    assert french_typography('Il a dit "non" ! Vraiment?') == f"Il a dit «{NBSP}non{NBSP}»{NBSP}! Vraiment{NBSP}?"
    assert french_typography("Rendez-vous à 10:30 : pas avant.") == f"Rendez-vous à 10:30{NBSP}: pas avant."
    assert french_typography("Quoi ?!") == f"Quoi{NBSP}?!"


def test_wrap_text_keeps_two_balanced_lines_and_never_breaks_on_nbsp():
    rules = Readability()
    text = f"Je ne sais pas quoi te dire, mais demain on part{NBSP}!"
    top, bottom = wrap_text(text, rules).split("\n")
    assert top == "Je ne sais pas quoi te dire," and bottom.endswith(f"part{NBSP}!")
    assert wrap_text("Court.", rules) == "Court."


def test_budget_follows_reading_speed_and_two_lines():
    rules = Readability(max_cps=17.0)
    assert budget(Cue(0.0, 2.0, "x"), rules) == 34
    assert budget(Cue(0.0, 7.0, "x"), rules) == 84


def test_chrf_is_100_for_identical_text_and_lower_for_different_text():
    assert chrf("Bonjour à tous", "Bonjour à tous") == pytest.approx(100.0)
    assert 0 < chrf("Bonjour tout le monde", "Bonjour à tous") < 100
    assert chrf("", "Bonjour") == 0.0


def test_parse_json_array_tolerates_trailing_commas_of_small_local_models():
    answer = 'Voici :\n[\n {"id": 1, "text": "Regarde-moi ça !",\n },\n {"id": 2, "text": "Non.",},\n]'
    assert parse_json_array(answer) == [{"id": 1, "text": "Regarde-moi ça !"}, {"id": 2, "text": "Non."}]
    assert parse_json_array('[{"id": 3, "text": "a, b"}]') == [{"id": 3, "text": "a, b"}]
