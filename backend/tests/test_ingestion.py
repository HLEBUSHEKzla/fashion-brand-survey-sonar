import io
import json

import docx

from app.modules.ingestion.domain.anonymizer import Anonymizer
from app.modules.ingestion.domain.parsers import guess_roles, parser_for

SRT = """1
00:00:01,000 --> 00:00:04,000
Speaker 1: Розкажіть, як минає ваш день?

2
00:00:04,500 --> 00:00:09,000
Speaker 2: Зранку вдягаю колготки, а до обіду вони сповзають.

3
00:00:09,100 --> 00:00:12,000
Speaker 2: Доводиться підтягувати в туалеті.
"""

VTT = """WEBVTT

00:00:01.000 --> 00:00:03.000
<v Speaker 1>Мене чути? Так, я готова.

00:00:03.500 --> 00:00:06.000
<v Speaker 2>Що ви відчуваєте, коли бачите рекламу білизни?

00:00:06.500 --> 00:00:09.000
<v Speaker 1>Мене дратує, коли все зводять до сексуальності.
"""


def test_srt_merges_same_speaker_and_keeps_time():
    src = parser_for("T09.srt").parse("T09.srt", SRT.encode(), {})[0]
    assert src.respondent_code == "T09" and src.source_type == "transcript"
    assert len(src.turns) == 2  # дві репліки Speaker 2 злились
    assert src.turns[1].start == 4.5 and src.turns[1].end == 12.0


def test_vtt_roles_by_questions_even_if_labels_swapped():
    """Мітка Speaker 1 тут належить респондентці: роль визначається за тим, хто ставить питання."""
    src = parser_for("T08.vtt").parse("T08.vtt", VTT.encode(), {})[0]
    roles = guess_roles(src.turns)
    assert roles["Speaker 2"] == "interviewer"
    assert roles["Speaker 1"] == "respondent"


def test_json_low_confidence_segments_marked():
    data = {"service": "TestScribe", "segments": [
        {"start": 0, "end": 2, "speaker": "S0", "text": "Яку щільність ви носите?", "confidence": 0.95},
        {"start": 2, "end": 4, "speaker": "S1", "text": "Шістдесят день", "confidence": 0.41},
    ]}
    src = parser_for("T07.json").parse("T07.json", json.dumps(data).encode(), {})[0]
    assert src.service == "TestScribe"
    assert src.turns[1].low_confidence == ["Шістдесят день"]


def test_docx_interview():
    d = docx.Document()
    d.add_paragraph("Інтерв'юер: Що вас дратує в колготках?")
    d.add_paragraph("Респондентка: Шви на пальцях натирають.")
    buf = io.BytesIO()
    d.save(buf)
    src = parser_for("I09.docx").parse("I09.docx", buf.getvalue(), {})[0]
    assert [t.speaker_label for t in src.turns] == ["Інтерв'юер", "Респондентка"]


def test_forms_csv_open_and_closed_and_minors_skipped():
    csv_text = ("respondent_id,name,contact,age_group,Q1,Q2\n"
                "F01,Олена Гнатюк,@olena_h,25–34,щодня,\"Колготки сповзли на роботі, довелося перевдягатись\"\n"
                "F02,Тест Тестенко,,до 18,щодня,Мені 16 і я ношу колготки щодня до школи\n")
    plan = {"Q1": {"type": "single"}, "Q2": {"type": "open"}}
    out = parser_for("forms.csv").parse("forms.csv", csv_text.encode(), plan)
    assert [s.respondent_code for s in out if not s.minor] == ["F01"]
    assert out[1].minor and not out[1].turns and not out[1].answers  # від неповнолітньої лишається тільки лічильник
    assert out[0].answers["Q1"] == "щодня"
    assert out[0].turns[0].question_id == "Q2"


def test_minor_is_found_in_google_forms_wording():
    from app.modules.ingestion.domain.parsers import is_minor

    assert is_minor({"Скільки тобі років?": "17"}) and is_minor({"Ваш вік": "до 18"})
    assert not is_minor({"Ваш вік": "18–24"}) and not is_minor({"Скільки років ти носиш колготи?": "10"})


def test_anonymizer_contacts_and_names():
    a = Anonymizer(known_names=["Олена Гнатюк"], known_contacts=["@olena_h"])
    text = a("Мене звати Олена, пишіть @olena_h або на +380 67 418 25 93, подруга Соломія теж каже, mail: o@ex.com")
    for leaked in ("Олена", "olena_h", "418", "Соломія", "o@ex.com"):
        assert leaked not in text
    assert "[ТЕЛЕФОН]" in text and "[EMAIL]" in text


def test_anonymizer_keeps_ordinary_words():
    a = Anonymizer()
    text = "Мені подобаються чорні колготки. Ношу їх у Києві щодня, ціна 300 грн за 40 ден."
    assert a(text) == text


def test_upload_and_unsupported_format(client, project, analyst):
    pid = project["id"]
    r = client.post(f"/api/projects/{pid}/files", headers=analyst, files={"file": ("T09.srt", SRT.encode(), "text/plain")})
    assert r.status_code == 200 and r.json()["fragments"] >= 1
    bad = client.post(f"/api/projects/{pid}/files", headers=analyst, files={"file": ("x.pdf", b"%PDF", "application/pdf")})
    assert bad.status_code == 422
