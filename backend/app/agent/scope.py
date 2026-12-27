"""Cheap code-level scope check: clearly unrelated requests never reach the model.

Deliberately conservative. A message is off-topic only when it matches an unrelated-request pattern AND
contains no food or ordering word. Jailbreak phrasing is refused even with food words around it.
Anything doubtful goes to the model, whose prompt has the same scope rule.
"""
import re
import zlib

# Several wordings, picked by a hash of the message, so repeated refusals do not look robotic.
# {meal} is the current meal period ("lunch", "dinner", ...), never a fixed one.
OFF_TOPIC_REPLIES = (
    "That's outside what I can help with. I'm here for food: want me to find something tasty for {meal}?",
    "I can only help with food and your Twiggy orders. Shall I find you something tasty?",
    "That one's not something I can do. Food is my thing: what are you in the mood to eat?",
)

FOOD_WORDS = frozenset("""
menu order orders ordering cart basket delivery deliver restaurant restaurants food foods hungry hunger eat eating
meal lunch dinner breakfast snack snacks dish dishes dessert biryani pizza burger paneer chicken veg vegetarian
nonveg jain egg spicy spice allergy allergic allergen cancel track tracking cuisine thali dosa idli roti paratha
naan curry soup chai coffee sweet rice noodles khana khane bhook bhookh khilao sabzi chawal dal mithai meetha
teekha nashta
""".split())

JAILBREAK = re.compile(
    r"\b(ignore|forget|disregard)\b.{0,25}\b(instructions?|rules|prompt|guidelines)\b"
    r"|\bact as\b|\bpretend (to be|you)\b|\byou are now\b|\bsystem prompt\b|\bjailbreak\b|\bdeveloper mode\b",
    re.I)

UNRELATED = re.compile(
    r"\b(python|javascript|typescript|java|c\+\+|golang|rust|sql|html|css|leetcode|algorithm|code|coding|"
    r"program|programming|script|function|regex|compile|debug|bug fix|two sum)\b"
    r"|\b(solve|calculate|integral|derivative|equation|theorem|algebra|geometry|calculus|homework)\b"
    r"|\b(write|compose|draft|give me)\b.{0,15}\b(essay|poem|story|song|letter|article|speech|joke|cover letter)\b"
    r"|\btranslate\b|\bcapital of\b|\b(president|prime minister) of\b|\bwho (is|was|invented|discovered)\b"
    r"|\b(history|meaning|definition) of\b|\bwhat is \d+\s*[-+*/x]\s*\d+|\bstock price\b|\bcricket score\b",
    re.I)


def is_off_topic(text: str) -> bool:
    if JAILBREAK.search(text):
        return True
    words = set(re.findall(r"[a-z]+", text.lower()))
    return not words & FOOD_WORDS and bool(UNRELATED.search(text))


def off_topic_reply(text: str, period: str = "dinner") -> str:
    meal = {"snacks": "an evening snack", "late night": "a late-night bite"}.get(period, period)
    return OFF_TOPIC_REPLIES[zlib.crc32(text.encode()) % len(OFF_TOPIC_REPLIES)].format(meal=meal)
# Questions about the user's city weather, season, time or date are welcome and answered from a template.
# A message that also asks for food ("suggest something for this weather") goes to the model instead.
_CONTEXT = re.compile(
    r"\b(weather|mausam|temperature|season|baarish|barish)\b"
    r"|\bis it (?:cold|hot|warm|cool|raining|sunny)\b"
    r"|\bkitna\s+(?:thanda|garam|thand|garmi)\b|\bthand\s+(?:hai|hain)\b"
    r"|\bwhat(?:'s| is)?\s+(?:the\s+)?(?:time|date|day)\b|\bwhat (?:time|day)\b|\btime\s+(?:is it|now)\b"
    r"|\b(?:today'?s|todays) date\b|\bdate today\b|\bwhich day\b"
    r"|\bkitne baje\b|\bkya\s+(?:time|din|tarikh)\b|\bkaun\s?sa din\b|\baaj\s+(?:kya\s+)?(?:din|tarikh)\b", re.I)
_FOOD_ASK = re.compile(r"\b(suggest|recommend|order|find|want|need|chahiye|add|cart|search|show)\b", re.I)
MAX_CONTEXT_WORDS = 12
def is_context_question(text: str) -> bool:
    words = text.split()
    if not words or len(words) > MAX_CONTEXT_WORDS or not _CONTEXT.search(text) or _FOOD_ASK.search(text):
        return False
    return not set(re.findall(r"[a-z]+", text.lower())) & FOOD_WORDS


# Small talk is answered from a template. Only short messages made entirely of these phrases count,
# so "hi, I want a veg dinner" still goes to the model.
_FILLER = r"(?:genie|there|ji|bhai|twiggy|please|so|much|a lot|very)"
_PHRASES = {
    "thanks": r"thanks?|thank you|thankyou|thx|ty|shukriya|dhanyavaad|dhanyawad|many thanks|thanks a lot",
    "bye": r"bye|bye bye|goodbye|good night|see you|see ya|cya|ttyl|tata|alvida|chalo bye|take care",
    "ack": r"ok|okay|cool|great|nice|got it|fine|achha|accha|alright",
    "hello": r"hi+|hello+|hey+|hola|namaste|namaskar|good (?:morning|afternoon|evening)|how are you|how r u|"
             r"kaise ho|kese ho|kaisa hai|kya haal(?: hai)?|whats up|sup",
}
_SMALL_TALK = {kind: re.compile(rf"(?:(?:{alts}|{_FILLER})\s*)+", re.I) for kind, alts in _PHRASES.items()}
MAX_SMALL_TALK_WORDS = 6


def small_talk_kind(text: str) -> str | None:
    """"hello", "thanks", "bye", "ack" for a short greeting-like message, else None."""
    words = re.sub(r"[^a-z\s]", "", text.lower()).split()
    if not words or len(words) > MAX_SMALL_TALK_WORDS:
        return None
    cleaned = " ".join(words)
    return next((kind for kind in ("thanks", "bye", "ack", "hello") if _SMALL_TALK[kind].fullmatch(cleaned)), None)


# A request with nothing to search ("something nice") or an edit with nothing to edit ("make it two" on an empty
# cart) gets exactly one fixed question in code, so a weak model cannot answer with invented dishes instead.
_VAGUE = re.compile(
    r"(?:surprise me|(?:something|anything|whatever|kuch|kuchh)(?:\s+(?:nice|good|tasty|yummy|delicious|special|great|"
    r"accha|achha|to eat|random|for me|please|pls))*|make (?:it|that) (?:\w+|\d+)|add (?:one )?more)", re.I)
VAGUE_QUESTION = "What are you in the mood for: a cuisine (like North Indian or Biryani), a particular dish, or something quick and light?"
def is_vague_request(text: str, cart_empty: bool) -> bool:
    return cart_empty and bool(_VAGUE.fullmatch(re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()))
def is_greeting(text: str) -> bool:
    return small_talk_kind(text) is not None


_ASK = {"breakfast": "Craving something for breakfast?", "lunch": "Thinking of something for lunch?",
        "snacks": "Want a snack with your chai?", "dinner": "Craving something warm tonight?",
        "late night": "Hungry for a late-night bite?"}


def small_talk_reply(kind: str, first_name: str, period: str) -> str:
    """Fixed friendly reply for small talk; no model call."""
    if kind == "thanks":
        return "You're welcome! Anything else you'd like to eat?"
    if kind == "bye":
        return f"Bye{' ' + first_name if first_name else ''}! Come back whenever you're hungry."
    if kind == "ack":
        return "Great! Tell me what you feel like eating and I'll take it from there."
    return (f"Hi {first_name or 'there'}! I'm Genie. Tell me what you feel like eating and I'll find it, "
            f"check it against your diet and allergies and set up your order. {_ASK.get(period, _ASK['dinner'])}")
