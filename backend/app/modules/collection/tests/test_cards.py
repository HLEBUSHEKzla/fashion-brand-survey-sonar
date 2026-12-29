"""Картка речі: чого бракує, які стовпчики продажів беремо, що справді є зображенням."""
from app.modules.collection.domain.cards import image_type, lacking, read_columns


def test_a_maker_needs_three_things():
    assert lacking({}, {}) == ["посадка", "матеріал", "розміри"]
    assert lacking({"fit": "вільна", "material": "  "}, {"sizes": {"S": 0}}) == ["матеріал", "розміри"]
    assert lacking({"fit": "вільна", "material": "льон"}, {"sizes": {"S": 3}}) == []


def test_columns_with_people_are_dropped():
    found, personal = read_columns(["Товар", "Продано", "За повною ціною", "Ціна", "Залишок", "Тижнів", "ПІБ", "E-mail"])
    assert found == {"name": 0, "sold": 1, "full": 2, "price": 3, "stock": 4, "weeks": 5} and personal == ["ПІБ", "E-mail"]


def test_name_does_not_make_an_image():
    assert image_type(b"\xff\xd8\xff\xe0") == "image/jpeg" and image_type(b"RIFF0000WEBP") == "image/webp" and image_type(b"<svg>") is None
