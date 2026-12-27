"""Small talk without a model call, no silent turns, and the conversation list API."""
import asyncio
import pytest
from sqlalchemy import select
from app.agent.handler import handle_turn
from app.agent.loop import EMPTY_REPLY
from app.agent.scope import OFF_TOPIC_REPLIES, is_greeting, off_topic_reply, small_talk_kind
from app.agent.state import get_or_create_conversation
from app.errors import RuleError
from app.llm.providers import ChatResult
from app.llm.router import RouterResult
from app.models import Message
from app.services import conversations as convs
from tests.conftest import make_user
from tests.test_agent_guards import FakeMCP, ScriptedModel


class FixedReply:
    """A model that answers every call with the same text and counts the calls."""
    def __init__(self, text):
        self.text, self.calls = text, 0

    async def chat_stream(self, messages, tools=None, validate_tools=None):
        self.calls += 1
        yield "done", RouterResult(ChatResult(self.text, []), "fake")


def turn(session, user, model, text, conv=None):
    conv = conv or get_or_create_conversation(session, user)

    async def go():
        return [e async for e in handle_turn(session, conv, user, FakeMCP(), model, text, None)]
    return conv, asyncio.run(go())


def reply_text(events):
    return "".join(d["text"] for n, d in events if n == "token").strip()


@pytest.mark.parametrize("text,kind", [("Hi", "hello"), ("hii", "hello"), ("Hello Genie!", "hello"), ("good evening", "hello"),
                                       ("how are you", "hello"), ("namaste", "hello"), ("kaise ho", "hello"),
                                       ("thanks", "thanks"), ("Thank you so much", "thanks"), ("ok", "ack"), ("bye", "bye")])
def test_small_talk_is_recognised(text, kind):
    assert small_talk_kind(text) == kind and is_greeting(text)


@pytest.mark.parametrize("text", ["hi, I want a veg dinner", "any coding language example code", "ok add two biryani", ""])
def test_real_requests_are_not_small_talk(text):
    assert not is_greeting(text)


def test_greeting_is_answered_from_a_template_with_quick_replies(session):
    user = make_user(session)
    user.name = "Asha Rao"
    model = FixedReply("should not be used")
    conv, events = turn(session, user, model, "Hi")
    text = reply_text(events)
    assert text.startswith("Hi Asha! I'm Genie.") and model.calls == 0
    assert next(d for n, d in events if n == "suggestions")["items"]
    assert session.scalars(select(Message).where(Message.conversation_id == conv.id, Message.role == "assistant")).one().content == text


def test_thanks_and_bye_get_short_replies_without_the_model(session):
    user, model = make_user(session), FixedReply("x")
    assert "You're welcome" in reply_text(turn(session, user, model, "thanks")[1])
    assert reply_text(turn(session, user, model, "bye")[1]).startswith("Bye")
    assert model.calls == 0


def test_off_topic_wording_varies_but_is_stable_per_message():
    assert off_topic_reply("write python") == off_topic_reply("write python")
    assert {off_topic_reply(f"code {i}") for i in range(30)} == {r.format(meal="dinner") for r in OFF_TOPIC_REPLIES}


@pytest.mark.parametrize("raw", ["", "   ", "<think>the user said hi, I should greet</think>", "<think>never closed"])
def test_empty_model_reply_still_gives_a_visible_answer(session, raw):
    user = make_user(session)
    conv, events = turn(session, user, ScriptedModel([], final=raw), "I want a veg dinner")
    assert reply_text(events) == EMPTY_REPLY
    stored = session.scalars(select(Message).where(Message.conversation_id == conv.id, Message.role == "assistant")).all()
    assert [m.content for m in stored] == [EMPTY_REPLY]


def test_a_turn_that_crashes_leaves_a_visible_note(session):
    class Broken:
        async def chat_stream(self, *a, **k):
            raise RuntimeError("boom")
            yield
    user = make_user(session)
    with pytest.raises(RuntimeError):
        turn(session, user, Broken(), "I want a veg dinner")
    last = session.scalars(select(Message).where(Message.role == "assistant")).all()[-1]
    assert "didn't finish" in last.content


def test_list_has_title_preview_count_and_newest_first(session):
    user = make_user(session)
    older, _ = turn(session, user, FixedReply("Here are two options."), "I want something warm for dinner please")
    newer, _ = turn(session, user, FixedReply("Done."), "Veg dinner under 300")
    turn(session, user, FixedReply("Anything else?"), "and add a veg starter too", conv=older)  # touches the older one last
    listed = convs.list_conversations(session, user)
    assert [c["id"] for c in listed] == [older.id, newer.id]
    assert listed[0]["title"] == "I want something warm for dinner please"
    assert listed[0]["preview"] == "Anything else?" and listed[0]["message_count"] == 4


def test_new_conversation_is_empty_unlisted_and_reused(session):
    user = make_user(session)
    turn(session, user, FixedReply("ok"), "veg dinner")
    fresh = convs.create_conversation(session, user)
    assert fresh["message_count"] == 0 and fresh["title"] == "New chat"
    assert convs.create_conversation(session, user)["id"] == fresh["id"]
    assert fresh["id"] not in [c["id"] for c in convs.list_conversations(session, user)]
    assert session.get(type(get_or_create_conversation(session, user, fresh["id"])), fresh["id"]).state == "BROWSING"


def test_only_the_owner_can_rename_or_delete(session):
    owner, other = make_user(session), make_user(session)
    conv, _ = turn(session, owner, FixedReply("ok"), "veg dinner")
    for action in (lambda: convs.rename_conversation(session, other, conv.id, "mine"),
                   lambda: convs.delete_conversation(session, other, conv.id),
                   lambda: convs.get_owned(session, other, conv.id)):
        with pytest.raises(RuleError) as err:
            action()
        assert err.value.code == "NOT_FOUND"
    assert convs.list_conversations(session, other) == []
    assert convs.rename_conversation(session, owner, conv.id, "  Dinner   plan ")["title"] == "Dinner plan"
    with pytest.raises(RuleError):
        convs.rename_conversation(session, owner, conv.id, "   ")


def test_delete_removes_conversation_and_messages(session):
    user = make_user(session)
    conv, _ = turn(session, user, FixedReply("ok"), "veg dinner")
    convs.delete_conversation(session, user, conv.id)
    assert convs.list_conversations(session, user) == []
    assert session.scalars(select(Message).where(Message.conversation_id == conv.id)).all() == []
