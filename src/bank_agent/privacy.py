import re

HIDDEN = "[hidden]"
PRIVATE_WORDS = ["pin", "cvv", "password", "otp", "code", "passcode", "cvc"]

LONG_NUMBER = re.compile(r"(?<![$\d])\d(?:[ -]?\d){5,}")
NUMBER_AFTER_WORD = re.compile(
    rf"\b({'|'.join(PRIVATE_WORDS)})\b([^\d.!?\n]{{0,25}})\d{{3,}}", re.IGNORECASE
)
PASSWORD = re.compile(r"\b(password|passcode)(\s*(?:is|was|:|=)\s*)\S+", re.IGNORECASE)


def hide_private(text: str) -> str:
    text = LONG_NUMBER.sub(HIDDEN, text)
    text = PASSWORD.sub(rf"\1\2{HIDDEN}", text)
    return NUMBER_AFTER_WORD.sub(rf"\1\2{HIDDEN}", text)
