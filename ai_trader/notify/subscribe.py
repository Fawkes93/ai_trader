"""Add or remove a Telegram chat from the message audience.

A subscription is not a Factor user and does not place orders.
"""

from __future__ import annotations


def subscribe_chat(repo: object, chat_id: str) -> str:
    number = _chat_int(chat_id)
    if number is None:
        return "This chat cannot be subscribed."
    repo.add_telegram_chat(number)  # type: ignore[attr-defined]
    return "Subscribed. This chat gets AI trader messages."


def unsubscribe_chat(repo: object, chat_id: str) -> str:
    number = _chat_int(chat_id)
    if number is None:
        return "This chat cannot be unsubscribed."
    repo.remove_telegram_chat(number)  # type: ignore[attr-defined]
    return "Unsubscribed. This chat will no longer get AI trader messages."


def _chat_int(chat_id: str) -> int | None:
    text = str(chat_id).strip()
    digits = text[1:] if text.startswith("-") else text
    if not digits.isdigit():
        return None
    return int(text)
