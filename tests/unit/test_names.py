import pytest

from backend.utils.names import normalized_name


@pytest.mark.parametrize(
    "input, expected",
    [
        pytest.param("Python", "Python", id="single_word"),
        pytest.param("Python Developer", "Python Developer", id="multiple_words"),
        pytest.param("  Python", "Python", id="leading_spaces"),
        pytest.param("Python  ", "Python", id="trailing_spaces"),
        pytest.param("Python   Developer", "Python Developer", id="multiple_spaces"),
        pytest.param("", "", id="empty_string"),
        pytest.param("   ", "", id="whitespace_only"),
        pytest.param("Python\tDeveloper", "Python Developer", id="tabs"),
        pytest.param("Python\nDeveloper", "Python Developer", id="newlines"),
        pytest.param(" \tPython  \n Developer ", "Python Developer", id="mixed_whitespace"),
        pytest.param("PyThOn", "PyThOn", id="case_preservation"),
    ],
)
def test_normalized(input, expected):
    assert normalized_name(input) == expected
