from subtil import edits
from subtil.export import srt
from subtil.models import Cue

CUES = [Cue(1.0, 2.0, "C'est toi, Clay ?"), Cue(3.0, 4.0, "Bonjour."), Cue(5.0, 6.5, "Clay et Claytone.")]


def setup(tmp_path):
    path = tmp_path / "Film.fr.srt"
    path.write_text(srt.render(CUES), encoding="utf-8")
    return path, tmp_path / "travail"


def texts(path):
    return [c.text for c in srt.parse(path.read_text(encoding="utf-8-sig"))]


def test_a_correction_is_written_and_can_be_undone_or_restored(tmp_path):
    path, work = setup(tmp_path)
    edits.save(path, work, "fr", {3.0: "Bonjuor."})  # faute de frappe
    edits.save(path, work, "fr", {3.0: "Salut."})
    assert texts(path)[1] == "Salut." and edits.entries(work, "fr")[3.0]["original"] == "Bonjour."
    assert edits.undo(path, work, "fr") == 1 and texts(path)[1] == "Bonjuor."
    assert edits.restore(path, work, "fr", 3.0) and texts(path)[1] == "Bonjour."
    assert edits.load(work, "fr") == {}  # revenu à la machine : plus une correction
    assert edits.undo(path, work, "fr") == 1 and texts(path)[1] == "Bonjuor."  # le rétablissement s'annule aussi


def test_replace_everywhere_is_one_step_and_whole_words_only(tmp_path):
    path, work = setup(tmp_path)
    changes = edits.replace_all(srt.parse(path.read_text(encoding="utf-8")), "Clay", "Claus")
    assert changes == {1.0: "C'est toi, Claus ?", 5.0: "Claus et Claytone."}
    edits.save(path, work, "fr", changes)
    assert texts(path) == ["C'est toi, Claus ?", "Bonjour.", "Claus et Claytone."]
    assert edits.undo(path, work, "fr") == 2 and texts(path) == [c.text for c in CUES]
    assert edits.undo(path, work, "fr") == 0


def test_a_removed_subtitle_comes_back_with_its_timing(tmp_path):
    path, work = setup(tmp_path)
    edits.save(path, work, "fr", {5.0: ""})
    assert texts(path) == ["C'est toi, Clay ?", "Bonjour."]
    assert edits.restore(path, work, "fr", 5.0)
    back = srt.parse(path.read_text(encoding="utf-8"))[2]
    assert (back.start, back.end, back.text) == (5.0, 6.5, "Clay et Claytone.")


def test_corrections_survive_a_new_translation(tmp_path):
    path, work = setup(tmp_path)
    edits.save(path, work, "fr", {3.0: "Salut.", 5.0: ""})
    fresh = [Cue(1.0, 2.0, "Toi, Clay ?"), Cue(3.02, 4.0, "Bonjour !"), Cue(5.0, 6.5, "Clay, Claytone.")]
    assert [c.text for c in edits.apply(fresh, edits.load(work, "fr"))] == ["Toi, Clay ?", "Salut.", ""]
