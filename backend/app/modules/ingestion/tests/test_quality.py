from app.modules.ingestion.domain.parsers import FormsCsvParser
from app.modules.ingestion.domain.quality import find_duplicates, respondent_flags, sample_warnings

LONG = ("колготки сповзають уже після обіду, тому на роботі постійно поправляю їх у туалеті, "
        "а ввечері на талії лишається червона смуга, і так щоразу з кожною новою парою")


def test_duplicate_is_found_and_original_kept():
    assert find_duplicates({"F01": LONG, "F02": LONG + " так", "F03": "зовсім інша відповідь про принти і настрій " * 3}) == {"F02": "F01"}


def test_short_same_answers_are_not_duplicates():
    assert find_duplicates({"F01": "не знаю", "F02": "не знаю"}) == {}


def test_careless_flags():
    q = {f"Q{i}": {"type": "likert"} for i in range(5)}
    q["P1"] = {"type": "price", "method": "van_westendorp_too_cheap"}
    q["P2"] = {"type": "price", "method": "van_westendorp_too_expensive"}
    a = {f"Q{i}": "5" for i in range(5)} | {"P1": "600", "P2": "300"}
    assert {f["kind"] for f in respondent_flags(["ні", "ок"], a, q)} == {"short", "straightlining", "inconsistent"}


def test_sample_is_never_called_representative():
    assert any("невипадкова" in w for w in sample_warnings({"form": 500}))


def test_google_forms_headers_with_question_text():
    csv = "Timestamp,Що вас дратує?\n1,Сповзають щодня\n".encode()
    src = FormsCsvParser().parse("x.csv", csv, {"Q1": {"text": "Що вас дратує?", "type": "open"}})
    assert src[0].turns[0].question_id == "Q1"


def test_resubmitted_form_with_small_edits_is_a_duplicate():
    edited = LONG.replace("постійно", "весь час").replace("щоразу", "завжди")
    assert find_duplicates({"F01": LONG, "F02": edited}) == {"F02": "F01"}


def test_same_topic_in_own_words_is_not_a_duplicate():
    other = ("мої колготки теж сповзають, але зранку в метро, і я просто купую на розмір більші, "
             "бо поправляти їх на людях незручно, а смуга на талії мене зовсім не хвилює")
    assert find_duplicates({"F01": LONG, "F02": other}) == {}
