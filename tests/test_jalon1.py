from subtil import languages
from subtil.media.audio import dialogue_filter
from subtil.models import AudioTrack, Word
from subtil.segment import Rules, segment, wrap
from subtil.stt.qwen3 import attach_punctuation
from subtil.vad import chunk_timeline


def track(channels: int, layout: str | None) -> AudioTrack:
    return AudioTrack(0, 1, "ac3", channels, layout, "ita", None, True, 0.0)


def words(*specs: tuple[float, float, str]) -> list[Word]:
    return [Word(s, e, t) for s, e, t in specs]


def test_languages_normalize_mkv_codes_and_names():
    assert languages.normalize("ita") == "it"
    assert languages.normalize("fre") == languages.normalize("fra") == "fr"
    assert languages.normalize("English") == "en"
    assert languages.normalize("und") is None
    assert languages.normalize(None) is None


def test_dialogue_filter_isolates_center_channel():
    assert dialogue_filter(track(6, "5.1(side)")) == "pan=mono|c0=FC"
    assert dialogue_filter(track(8, "7.1")) == "pan=mono|c0=FC"
    assert dialogue_filter(track(2, "stereo")) == "pan=mono|c0=0.5*c0+0.5*c1"
    assert dialogue_filter(track(1, "mono")) == "aformat=channel_layouts=mono"


def test_attach_punctuation_restores_original_text():
    text = "« Ciao, Marco! » Dov'è l'altro... - Boh."
    tokens = ["Ciao", "Marco", "Dov'è", "l'altro", "Boh"]
    assert attach_punctuation(text, tokens) == ["« Ciao,", "Marco! »", "Dov'è", "l'altro...", "- Boh."]


def test_chunk_timeline_covers_everything_and_cuts_in_silences():
    zones = [(0.0, 5.0), (6.0, 50.0), (52.0, 90.0), (120.0, 125.0)]
    chunks = chunk_timeline(zones, duration=200.0, max_duration=60.0)
    assert [(c.start, c.end) for c in chunks] == [(0.0, 51.0), (51.0, 105.0), (105.0, 165.0), (165.0, 200.0)]
    assert chunks[0].zones == [(0.0, 5.0), (6.0, 50.0)]
    assert chunks[-1].end == 200.0  # la fin sans parole détectée est transcrite aussi


def test_wrap_balances_two_lines_and_rejects_overflow():
    rules = Rules()
    short = words((0, 1, "Ciao."))
    assert wrap(short, rules) == "Ciao."
    long = words(*[(i, i + 1, w) for i, w in enumerate("Non so cosa dirti, ma domani andiamo tutti insieme al mare".split())])
    top, bottom = wrap(long, rules).split("\n")
    assert top == "Non so cosa dirti," and len(bottom) <= 42
    assert wrap(words(*[(i, i + 1, "parola") for i in range(20)]), rules) is None


def test_segment_breaks_on_sentences_and_pauses_and_fixes_timing():
    ws = words((0.0, 1.2, "Buongiorno."), (2.5, 3.0, "Come"), (3.1, 3.6, "stai?"), (8.0, 8.3, "Bene"))
    cues = segment(ws, Rules(min_gap=0.08))
    assert [c.text for c in cues] == ["Buongiorno.", "Come stai?", "Bene"]
    assert cues[0].end == 1.2 + 0.3  # maintien après la parole
    assert cues[2].end - cues[2].start >= 0.833


def test_segment_merges_a_too_short_cue_with_its_closest_neighbour():
    ws = words((0.0, 0.2, "What?"), (0.5, 0.8, "It's"), (0.8, 1.4, "Xavier."), (6.0, 6.8, "Okay."))
    cues = segment(ws, Rules(min_gap=0.08))
    assert [c.text for c in cues] == ["What? It's Xavier.", "Okay."]


def test_cues_made_only_of_cries_and_laughs_are_dropped():
    from subtil.segment import is_interjection

    assert all(is_interjection(w) for w in ["Ah,", "aaah!", "Hmm.", "haha", "Argh!", "あ、", "ふふ", "ああ。", "Uh...",
                                            "Øhm...", "Hæhæhæhæhæ!", "Ähm", "Ehm,", "Åh!"])
    assert not any(is_interjection(w) for w in ["my", "God!", "Yes.", "No", "Okay", "誰だ", "Happy",
                                                "Ja", "om", "øl", "Hej!", "I"])
    ws = words((0.0, 1.0, "Ah,"), (1.1, 1.5, "ah."), (4.0, 4.5, "Oh,"), (4.6, 5.2, "my"), (5.3, 6.0, "God!"),
               (9.0, 9.5, "あ、"), (9.6, 10.2, "わ、"), (10.3, 11.0, "あ。"))
    assert [c.text for c in segment(ws, Rules(min_gap=0.08))] == ["Oh, my God!"]


def test_words_the_engine_does_not_believe_are_dropped():
    ws = [Word(0.0, 0.4, "Hvad", 0.9), Word(0.5, 1.0, "så?", 0.95),  # sûr : gardé
          Word(4.0, 4.6, "Og", 0.1),  # fragment isolé peu sûr (musique)
          Word(8.0, 8.4, "Ja.", 0.2),  # phrase d'un mot, assez sûre
          Word(12.0, 12.5, "Sometimes", 0.01), Word(12.6, 13.0, "I", 0.02), Word(13.1, 13.6, "think", 0.05),
          Word(17.0, 17.4, "Ja.")]  # moteur sans probabilités (Qwen3-ASR) : jamais filtré
    assert [c.text for c in segment(ws, Rules(min_gap=0.08))] == ["Hvad så?", "Ja.", "Ja."]


def test_words_in_a_script_foreign_to_the_film_are_dropped():
    from subtil.segment import drop_foreign_scripts

    text = "Ærlig talt, Søren, det er jo ikke så svært at forstå. " * 5 + "Kom nu привет."
    danish = words(*[(i, i + 0.5, w) for i, w in enumerate(text.split())])
    assert [w.text for w in drop_foreign_scripts(danish)] == [w.text for w in danish if w.text != "привет."]
    japanese = words(*[(i, i + 1, t) for i, t in enumerate(["誰だ?", "ふふ、", "カメラ", "OK"] * 20 + ["привет"])])
    assert [w.text for w in drop_foreign_scripts(japanese)] == ["誰だ?", "ふふ、", "カメラ", "OK"] * 20


def test_cues_snap_to_nearby_shot_changes():
    ws = words((10.2, 10.8, "Hello"), (10.8, 11.6, "there."), (20.0, 20.5, "Bye"), (20.5, 21.0, "now."))
    cues = segment(ws, Rules(min_gap=0.083, max_cps=99), shots=[10.0, 12.2, 21.2])
    assert cues[0].start == 10.0  # parole 0,2 s après le changement de plan : début sur le plan
    assert cues[0].end == 12.2 - 0.083  # fin prolongée jusqu'à 2 images avant le plan suivant
    assert cues[1].end == 21.2 - 0.083  # pas de « flash » de quelques images sur le plan suivant


def test_close_cues_are_chained_instead_of_flickering():
    ws = words((0.0, 1.5, "First"), (1.5, 2.0, "sentence."), (2.6, 3.4, "Second"), (3.4, 4.0, "one."))
    cues = segment(ws, Rules(min_gap=0.08, max_cps=99))
    assert cues[0].end == 2.6 - 0.08  # 0,3 s d'écran vide évité : affiché jusqu'au suivant


def test_segment_keeps_hesitations_and_abbreviations_inside_sentence():
    ws = words((0.0, 0.3, "I'm"), (1.8, 2.3, "not"), (2.4, 2.9, "kidding."),
               (3.0, 3.3, "Okay,"), (3.4, 3.6, "Mr."), (3.7, 4.2, "America."))
    assert [c.text for c in segment(ws)] == ["I'm not kidding.", "Okay, Mr. America."]


def test_invented_subtitle_credits_and_their_name_fragments_are_dropped():
    def say(start, *texts):
        return [Word(start + i * 0.3, start + i * 0.3 + 0.25, t, 0.9) for i, t in enumerate(texts)]

    words = (say(270.0, "Ja,", "jeg", "er", "her.") + say(274.0, "Tekstet", "av") + say(277.0, "Nicolai")
             + say(290.0, "Winther") + say(400.0, "Hva", "skjer?") + say(2900.0, "Undertekster", "av", "Ai")
             + say(2904.0, "-Media"))
    assert [c.text for c in segment(words)] == ["Ja, jeg er her.", "Hva skjer?"]
    ja = say(10.0, "ご視聴ありがとうございました")
    assert segment(ja, sep="") == []


def test_latin_words_keep_their_spaces_in_a_language_written_without_them():
    from subtil.segment import join

    words = [Word(0.0, 0.2, t) for t in ["I'", "m", "the", "answer.", "天使に", "見つかる。", "Tails", "にする。"]]
    assert join(words, "") == "I'm the answer.天使に見つかる。Tailsにする。"
    assert join([Word(0.0, 0.2, t) for t in ["部隊", "8", "0", "0", "の"]], "") == "部隊800の"


def test_a_line_said_several_times_in_a_row_is_one_subtitle():
    def say(start, text):
        return [Word(start, start + 0.8, text, 0.9)]

    words = say(224.6, "Jeg kommer!") + say(226.1, "Jeg kommer!") + say(227.6, "jeg kommer") + say(240.0, "Ok.")
    cues = segment(words)
    assert [c.text for c in cues] == ["Jeg kommer!", "Ok."]
    assert cues[0].start == 224.6 and cues[0].end >= 228.4  # affiché pendant les trois
    # Trop éloignées (au-delà d'une longue pause), deux répliques identiques restent séparées.
    assert len(segment(say(10.0, "Hjelp!") + say(15.0, "Hjelp!"))) == 2


def test_doubts_point_at_unsure_cues_and_words_and_at_misheard_names():
    from subtil.doubts import collect, misheard
    from subtil.models import Cue

    sure = Cue(0.0, 1.0, "Hvad så?", [Word(0.0, 0.4, "Hvad", 0.9), Word(0.5, 1.0, "så?", 0.95)])
    one_word = Cue(2.0, 3.0, "Det er Clay.", [Word(2.0, 2.3, "Det", 0.9), Word(2.3, 2.6, "er", 0.9), Word(2.6, 3.0, "Clay.", 0.08)])
    unsure = Cue(4.0, 5.0, "Ha' det gode år.", [Word(4.0, 4.3, "Ha'", 0.08), Word(4.3, 4.6, "det", 0.09), Word(4.6, 5.0, "gode", 0.6)])
    no_probs = Cue(6.0, 7.0, "Ja.", [Word(6.0, 7.0, "Ja.")])
    assert collect([sure, one_word, unsure, no_probs]) == [
        {"start": 2.0, "unsure": False, "words": ["Clay."]},
        {"start": 4.0, "unsure": True, "words": ["Ha'", "det"]}]
    brief = {"corrections": [{"heard": "Clay", "likely": "Claus"}, {"heard": "I", "likely": "Ib"}]}
    assert misheard("Det er Clay.", brief) == ["« Clay » : sans doute « Claus »"]
    assert misheard("Det er Ida.", brief) == []  # « I » seul, pas dans « Ida »


def test_gibberish_is_flagged_to_the_translator_who_may_leave_it_out():
    import json

    from subtil.doubts import collect, foreign_letters
    from subtil.export import srt
    from subtil.models import Cue
    from subtil.translate import translate

    assert foreign_letters("Skal vi ikke sm decrepare tromanısk her?", "da")  # « ı » turc
    assert not foreign_letters("Søren går på æblet, é.", "da")
    assert not foreign_letters("Perché è così?", "it") and foreign_letters("Perché ø?", "it")
    assert not foreign_letters("tromanısk", "ja")  # pas de table pour cette langue : rien à dire
    garbled = Cue(2.0, 4.0, "Skal vi ikke sm decrepare tromanısk her?")
    assert collect([garbled], "da") == [{"start": 2.0, "unsure": True, "words": []}]

    class Model:
        sends = frozenset()

        def complete(self, messages):
            self.prompt = messages[-1]["content"]
            return json.dumps([{"id": 1, "text": "Bonjour."}, {"id": 2, "text": ""}])

    model = Model()
    out = translate([Cue(0.0, 1.5, "Hej."), garbled], "da", "fr", model, log=lambda _: None)
    assert "1 [max 25 chars, 1.5s]: Hej." in model.prompt and "2 [max 34 chars, 2.0s, unclear]:" in model.prompt
    assert srt.render(out).count("-->") == 1  # la réplique inintelligible n'est pas écrite


def test_sung_lines_from_the_brief_go_italic_or_away():
    from subtil.brief import style_songs
    from subtil.models import Cue
    from subtil.translate import cps

    cues = [Cue(0, 2, "Hej."), Cue(2, 4, "What a life,\nwhat a night!"), Cue(4, 6, "Skål!")]
    brief = {"songs": [{"first": 2, "last": 2}]}
    assert [c.text for c in style_songs(cues, brief)] == ["Hej.", "<i>What a life,</i>\n<i>what a night!</i>", "Skål!"]
    assert [c.text for c in style_songs(cues, brief, "drop")] == ["Hej.", "Skål!"]
    assert style_songs(cues, brief, "keep") == cues == style_songs(cues, {})  # fiche d'avant les chansons
    assert cps(style_songs(cues, brief)[1]) == cps(cues[1])  # les balises ne se lisent pas


def test_estimate_starts_from_reference_speeds_and_learns_from_this_machine(tmp_path):
    from subtil import estimate

    first = estimate.estimate(tmp_path, 6960.0)  # film de 1 h 56
    assert first.calibrated == 0 and round(first.total(2)[0] / 60) == 50 and round(first.total(2)[1], 2) == 0.25
    assert "vitesses de référence" in estimate.describe(first, 2)
    assert estimate.estimate(tmp_path, 6960.0, transcribed=True).total(0) == (0.0, 0.0)
    # Une carte graphique trois fois plus lente : l'estimation suit dès le premier film mesuré.
    estimate.record(tmp_path, 3600.0, 3 * 0.224 * 3600, None, [400.0, 300.0], 0.12)
    learned = estimate.estimate(tmp_path, 3600.0)
    assert learned.calibrated == 1 and round(learned.gpu) == round(3 * 0.224 * 3600) and learned.translate == 350.0
    assert learned.brief == 0.023 * 3600  # pas mesurée (fiche déjà faite) : référence gardée
    assert "vitesses de référence" not in estimate.describe(learned, 1)
    assert estimate.describe(first, 2).startswith("40 min à 1 h 0")
    assert [estimate.clock(m) for m in (45, 60, 65, 116)] == ["45 min", "1 h 00", "1 h 05", "1 h 56"]


def test_transcript_already_done_is_detected_per_track(tmp_path):
    from subtil.estimate import transcribed

    (tmp_path / "dialogue.a0.vocals_mel_band_roformer.speech.json").write_text("[]")
    assert not transcribed(tmp_path, 0)
    (tmp_path / "dialogue.a0.vocals_mel_band_roformer.da.whisper-xxl.json").write_text("{}")
    assert transcribed(tmp_path, 0) and transcribed(tmp_path) and not transcribed(tmp_path, 1)


def test_bilingual_ass_puts_the_original_on_top_and_the_translation_below(tmp_path):
    from subtil.export import ass
    from subtil.models import Cue

    path = ass.write([Cue(1.0, 3.5, "Skål!\n<i>What a life!</i>")], [Cue(1.0, 4.25, "Santé !\n<i>Quelle vie !</i>")],
                     tmp_path / "Un film danois.mkv", "fr")
    assert path.name == "Un film danois.fr.bilingue.ass"
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    assert r"Dialogue: 0,0:00:01.00,0:00:03.50,VO,,0,0,0,,Skål!\N{\i1}What a life!{\i0}" in lines
    assert r"Dialogue: 0,0:00:01.00,0:00:04.25,Traduction,,0,0,0,,Santé !\N{\i1}Quelle vie !{\i0}" in lines
