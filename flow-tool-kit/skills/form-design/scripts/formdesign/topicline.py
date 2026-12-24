"""A section's line of context from its title, when its questions name nothing to list: only a sentence that is sure to read as one
(issue 729: "Choose your workshops" was given "Tell us about your choose your workshops."). A title that names a topic is asked about;
any other gets the line that says how its questions are answered. Python 3 standard library only.
"""
from __future__ import annotations

# A title that ends on one of these names a topic of the person's: "Program Goals", "Experience with Children" has its own first word
TOPICS = set("goal background experience interest project program plan story idea need skill history team work event organization business child "
             "household family garden school education motivation preference reason situation role group community visit training career "
             "concern feedback vision request budget timeline hope".split())
HELPERS = {"is", "are", "was", "were", "do", "does", "did", "can", "could", "will", "would", "should", "have", "has", "we", "our", "us", "to"}
NOT_NAMED = {"i", "we", "you", "us", "me", "your", "my", "our", "is", "are", "was", "were", "will", "can", "do", "does", "to"}
ORDERS = {"choose", "pick", "select", "tell", "share", "describe", "list", "enter", "provide", "upload", "attach", "add", "give", "help", "join",
          "sign", "get", "let", "make", "meet", "find", "bring", "check", "confirm", "see", "apply", "register", "plan"}


def _one(word: str) -> str:
    word = word.lower().strip(",.;")
    return word[:-3] + "y" if word.endswith("ies") else word[:-1] if word.endswith("s") and not word.endswith("ss") else word


def line(topic: str, fields: list) -> str:
    """`topic`: the title as it reads inside a sentence."""
    words = topic.split()
    first, rest = words[0].lower(), {w.lower() for w in words[1:]}
    second = words[1].lower() if len(words) > 1 else ""
    asks = first == "why" and second and second not in HELPERS or first == "how" and second.startswith("you")  # never "How to apply", "Who can apply"
    if first == "your" and second and not rest & NOT_NAMED or asks:
        return f"Tell us about {topic}."
    # "Choose goals" is an order, "Plan" and "Work" alone are topics; "experience with children" is named by its first word
    if not ({first} | rest) & NOT_NAMED and (len(words) == 1 or first not in ORDERS) and {_one(words[0]), _one(words[-1])} & TOPICS:
        return f"Tell us about your {topic}."
    controls = {f.get("control") for f in fields if not f.get("ux_only")}
    if controls == {"MultiPicklist"}:
        return "Choose all that apply."
    if controls and controls <= {"Picklist", "Checkbox"}:
        return "Choose the answer that fits best."
    if controls and controls <= {"FileUpload", "ImageUpload"}:
        return "Add your files here."
    return "Answer in your own words." if controls <= {"TextArea", "TextInput", None} else "Answer what applies to you."
