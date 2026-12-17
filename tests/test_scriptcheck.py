from app.langs import EN, RU, TK
from app.scriptcheck import is_wrong_script


def test_turkmen_latin_is_ok():
    assert not is_wrong_script("Salam, nähili? Çaý içýärin, şol ýerde.", TK)


def test_cyrillic_with_turkmen_source_is_wrong():
    assert is_wrong_script("Привет, как дела?", TK)


def test_mixed_text_decided_by_majority():
    assert not is_wrong_script("Salam, men Ali, привет", TK)
    assert is_wrong_script("Привет всем, hello", TK)


def test_digits_and_symbols_only_pass():
    assert not is_wrong_script("12345 !!!", TK)


def test_check_only_for_turkmen_source():
    assert not is_wrong_script("Привет", RU)
    assert not is_wrong_script("Hello", EN)
