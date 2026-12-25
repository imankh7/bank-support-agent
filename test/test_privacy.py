import pytest

from bank_agent.privacy import hide_private


@pytest.mark.parametrize(
    "text, secret",
    [
        ("my card is 4111 1111 1111 1111", "1111"),
        ("card 4111-1111-1111-1111 was stolen", "4111"),
        ("account 00123456789", "123456"),
        ("My PIN is 4432", "4432"),
        ("pin: 4432", "4432"),
        ("the cvv on the back is 123", "123"),
        ("they texted me a code and I gave them 884213", "884213"),
        ("the code they sent me was 4821", "4821"),
        ("my password is hunter2", "hunter2"),
    ],
)
def test_private_data_is_hidden(text, secret):
    result = hide_private(text)
    assert secret not in result
    assert "[hidden]" in result


@pytest.mark.parametrize(
    "text",
    [
        "I was charged a $50 NSF fee",
        "The card ending in 1159 is frozen",
        "My mortgage is $450000",
        "The TFSA limit changed in 2026",
        "I forgot my PIN",
        "Ticket 12 was created",
    ],
)
def test_useful_text_is_kept(text):
    assert hide_private(text) == text
