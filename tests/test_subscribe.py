from ai_trader.db.repo import MemoryRepo
from ai_trader.notify.subscribe import subscribe_chat, unsubscribe_chat


def test_subscribe_stores_the_chat_and_not_a_factor_account():
    repo = MemoryRepo()
    text = subscribe_chat(repo, "555")
    assert text.startswith("Subscribed")
    assert repo.telegram_chats() == ["555"]
    again = subscribe_chat(repo, "555")
    assert again.startswith("Subscribed")
    assert repo.telegram_chats() == ["555"]


def test_unsubscribe_stops_the_chat():
    repo = MemoryRepo()
    subscribe_chat(repo, "555")
    text = unsubscribe_chat(repo, "555")
    assert text.startswith("Unsubscribed")
    assert repo.telegram_chats() == []
    subscribe_chat(repo, "555")
    assert repo.telegram_chats() == ["555"]


def test_bad_chat_is_rejected():
    repo = MemoryRepo()
    assert subscribe_chat(repo, "nope") == "This chat cannot be subscribed."
    assert repo.telegram_chats() == []
