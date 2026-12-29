"""Назовні йде лише тема, а вигадані праці далі каталогу не проходять."""
from app.modules.research.domain.query import leaks, same_title
from app.modules.research.infrastructure.catalogs import _abstract, public


def test_private_things_stay_inside():
    names, private = ["Лялька", "Олена Коваль", "Коваль"], ["Минулого разу вони сповзли просто на зустрічі з клієнтом"]
    assert leaks("durability willingness to pay clothing", names, private) == []
    assert leaks("бренд Лялька відгуки", names, private) and leaks("Koval коваль clothing", names, private)
    assert leaks("price 1200 hryvnia", names, private) == ["число"]
    assert leaks("вони сповзли просто на зустрічі", names, private) == ["дослівна цитата"]
    assert leaks("https://example.com", names, private) == ["адреса"]


def test_titles():
    assert same_title("When do purchase intentions predict sales", "When Do Purchase Intentions Predict Sales?")
    assert same_title("Accurately measuring willingness to pay", "Accurately measuring willingness to pay for consumer goods: a meta-analysis")
    assert not same_title("Tights sliding and brand loyalty", "When do purchase intentions predict sales?") and not same_title("", "x")


def test_abstract_and_inner_network():
    assert _abstract({"people": [1], "Most": [0], "buy": [2]}) == "Most people buy"
    assert not public("http://127.0.0.1/x") and not public("file:///c:/x") and not public("http://192.168.0.1/")
