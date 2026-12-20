"""Les règles qui dépendent de la langue valent pour toutes les écritures, pas seulement le latin."""

import json

from subtil.doubts import foreign_letters
from subtil.languages import NO_SPACE_LANGUAGES
from subtil.models import Word
from subtil.segment import drop_foreign_scripts, is_interjection, join, segment, width, wrap, Rules


def say(start, *texts, gap=0.3):
    return [Word(start + i * gap, start + i * gap + 0.25, t, 0.9) for i, t in enumerate(texts)]


def test_thai_keeps_the_spaces_whisper_wrote_and_adds_none(tmp_path):
    from subtil.stt.xxl import FasterWhisperXxlEngine

    produced = tmp_path / "th.json"
    pieces = ["สวัส", "ดี", "ครับ", " วันนี้", "อากาศ", "ดี"]  # morceaux de mots, une espace entre deux groupes
    produced.write_text(json.dumps({"segments": [{"words": [
        {"start": i, "end": i + 0.5, "word": p, "probability": 0.9} for i, p in enumerate(pieces)]}]}), encoding="utf-8")
    transcript = FasterWhisperXxlEngine("xxl").read(produced, "th")
    assert transcript.cues[0].text == "สวัสดีครับ วันนี้อากาศดี"
    assert "th" in NO_SPACE_LANGUAGES
    assert [c.text for c in segment(transcript.words(), sep="")] == ["สวัสดีครับ วันนี้อากาศดี"]


def test_line_width_ignores_combining_vowels():
    thai = "ผู้ใหญ่ที่นี่น่ารักมาก"  # voyelles et tons au-dessus ou en dessous des consonnes
    assert width(thai) < len(thai)
    words = [Word(0.0, 0.5, t) for t in ["ผู้ใหญ่", "ที่นี่", "น่ารัก", "มาก"] * 2]
    assert wrap(words, Rules(max_chars_per_line=len(join(words, "")) - 4), "") is not None


def test_sparse_katakana_and_iteration_marks_are_not_a_foreign_script():
    lines = ["人々は", "時々", "ここに", "いるよ。", "だから", "まだ", "わからない", "でしょう"] * 10 + ["コーヒー"]
    japanese = [Word(i, i + 0.5, t) for i, t in enumerate(lines)]
    assert [w.text for w in drop_foreign_scripts(japanese)] == lines
    chinese = [Word(i, i + 0.5, t) for i, t in enumerate(["我们", "今天", "去", "哪里"] * 30 +["ありがとう"])]
    assert "ありがとう" not in [w.text for w in drop_foreign_scripts(chinese)]


def test_hesitations_in_other_scripts_are_dropped_but_not_words_that_look_alike():
    cries = ["음...", "어어", "嗯。", "呃，", "哈哈哈", "Хм.", "Эээ", "хаха", "آه!", "ممم", "אה", "הממ",
             "हम्म", "आह!", "อืม", "เอ่อ", "ฮ่าฮ่า"]
    assert all(is_interjection(w) for w in cries), [w for w in cries if not is_interjection(w)]
    words = ["А", "о", "오후", "아이", "हम", "我", "Ну", "ها", "что"]
    assert not any(is_interjection(w) for w in words), [w for w in words if is_interjection(w)]
    ws = say(0.0, "อื", "ม") + say(5.0, "ไป", "ไหน", "มา")
    assert [c.text for c in segment(ws, sep="")] == ["ไปไหนมา"]


def test_invented_credits_in_other_languages_are_dropped():
    for sep, texts in [
        (" ", ["시청해", "주셔서", "감사합니다."]),
        (" ", ["Субтитры", "сделал", "DimaTorzok"]),
        (" ", ["اشتركوا", "في", "القناة"]),
        (" ", ["İzlediğiniz", "için", "teşekkürler!"]),
        (" ", ["Cảm", "ơn", "các", "bạn", "đã", "theo", "dõi"]),
        ("", ["谢谢", "观看"]),
        ("", ["ขอบคุณที่รับชม"]),
    ]:
        kept = segment(say(0.0, "Bonjour.") + say(100.0, *texts), sep=sep)
        assert [c.text for c in kept] == ["Bonjour."], texts


def test_foreign_letters_are_checked_in_more_latin_alphabets():
    assert not foreign_letters("Bunu ışığa götür, İstanbul'a.", "tr")
    assert foreign_letters("Bunu ışığa götür, søren.", "tr")
    assert not foreign_letters("Tôi không biết được điều đó.", "vi")
    assert foreign_letters("Tôi không biết ølen.", "vi")
    assert not foreign_letters("Это просто Maria.", "ru")  # autre alphabet : pas de table, rien à vérifier


def test_config_written_with_a_bom_is_read(tmp_path):
    # Le Bloc-notes et PowerShell 5 (Set-Content -Encoding UTF8) écrivent une marque BOM en tête.
    from subtil import config

    path = tmp_path / "subtil.toml"
    path.write_text('\ufeff[paths]\nwork_dir = "C:/subtil/travail"\n', encoding="utf-8")
    assert config.load(path).data["paths"]["work_dir"] == "C:/subtil/travail"
