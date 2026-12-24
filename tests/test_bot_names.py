"""Links go to the gym's own bot, whichever that is."""

import pytest

from app.bots.common.client import BotApiError
from app.core.config import get_settings
from app.models import Platform
from app.services import bot_names


@pytest.fixture(autouse=True)
def forget(monkeypatch):
    monkeypatch.setattr(bot_names, "_known", {})
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "")


class _Bot:
    def __init__(self, answer):
        self.answer, self.asked = answer, 0

    def call(self, method):
        self.asked += 1
        if self.answer is None:
            raise BotApiError("down")
        return {"username": self.answer}


@pytest.mark.parametrize("answer,name", [("iron_bot", "iron_bot"), (None, "")])
def test_the_platform_is_asked_once(monkeypatch, answer, name):
    bot = _Bot(answer)
    monkeypatch.setattr(bot_names, "build_client", lambda platform: bot)
    assert [bot_names.of(Platform.TELEGRAM) for _ in range(3)] == [name] * 3
    assert bot.asked == 1


def test_what_the_operator_wrote_comes_first_and_no_token_is_no_bot(monkeypatch):
    assert bot_names.of(Platform.TELEGRAM) == ""
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "@iron_bot")
    assert bot_names.of(Platform.TELEGRAM) == "iron_bot"
