import json
import re

from subtil.condense import condense, extend
from subtil.models import Cue
from subtil.translate import Readability

RULES = Readability(max_cps=17.0)


class FakeModel:
    """Réécrit chaque sous-titre demandé en ne gardant que ses deux premiers mots."""

    sends = frozenset()

    def __init__(self):
        self.calls = 0

    def complete(self, messages):
        self.calls += 1
        found = re.findall(r"^(\d+) \[.*\| current French: (.*)$", messages[-1]["content"], re.MULTILINE)
        return json.dumps([{"id": int(i), "text": " ".join(t.split()[:2]) + "."} for i, t in found])


def test_extend_uses_the_following_silence_before_rewriting():
    cues = [Cue(0.0, 1.0, "Vingt-cinq caractères ici."), Cue(3.0, 4.0, "Suite.")]
    out = extend(cues, RULES)
    assert out[0].end > 1.0 and out[0].end <= 2.0  # au plus 1 s de plus, avant le suivant
    assert out[1] == cues[1]


def test_condense_rewrites_only_what_is_still_too_fast():
    source = [Cue(0.0, 1.0, "I really cannot believe you did that again."), Cue(1.1, 3.0, "Fine.")]
    cues = [Cue(0.0, 1.0, "Je n'arrive vraiment pas à croire que tu aies refait ça."), Cue(1.1, 3.0, "Bien.")]
    model = FakeModel()
    out = condense(cues, source, "en", "fr", model, RULES, log=lambda _: None)
    assert out[0].text == "Je n'arrive." and out[1].text == "Bien."
    assert model.calls == 1  # plus rien de trop rapide après la première passe


def test_condense_keeps_the_best_version_when_the_model_does_not_shorten():
    class Stubborn(FakeModel):
        def complete(self, messages):
            self.calls += 1
            return "pas du JSON"

    cues = [Cue(0.0, 0.9, "Une réplique beaucoup trop longue pour son temps.")]
    model = Stubborn()
    out = condense(cues, cues, "en", "fr", model, RULES, rounds=2, log=lambda _: None)
    assert out[0].text == cues[0].text and model.calls == 2
