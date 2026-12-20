from pathlib import Path

from subtil.export import srt
from subtil.models import Cue


def test_format_timestamp():
    assert srt.format_timestamp(0) == "00:00:00,000"
    assert srt.format_timestamp(3725.5) == "01:02:05,500"
    assert srt.format_timestamp(0.8334) == "00:00:00,833"


def test_render_numbers_cues_and_separates_blocks():
    cues = [Cue(1.0, 2.5, "Ciao."), Cue(3.0, 5.0, "Come stai?\nBene.")]
    assert srt.render(cues) == (
        "1\n00:00:01,000 --> 00:00:02,500\nCiao.\n"
        "\n"
        "2\n00:00:03,000 --> 00:00:05,000\nCome stai?\nBene.\n"
    )


def test_write_names_file_for_kodi(tmp_path: Path):
    video = tmp_path / "Un film italien (1960).mkv"
    path = srt.write([Cue(0.0, 1.0, "« Déjà ! »")], video, "fr")
    assert path.name == "Un film italien (1960).fr.srt"
    assert path.read_bytes().decode("utf-8").startswith("1\r\n00:00:00,000 --> 00:00:01,000\r\n« Déjà ! »")
