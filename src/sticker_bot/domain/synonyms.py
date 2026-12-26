"""Words that should find each other. Add groups freely."""

_GROUPS = (
    "cat kitten kitty meow billi",
    "dog puppy pup doggo woof",
    "bear teddy panda",
    "rabbit bunny",
    "love romance romantic couple crush",
    "happy joy glad cheerful",
    "sad unhappy depressed upset",
    "angry mad rage furious",
    "funny meme humor comedy lol",
    "cute kawaii adorable chibi",
    "anime manga waifu",
    "sleep sleepy tired nap",
    "food eat hungry snack",
    "party celebrate celebration birthday",
    "work office job",
    "study school exam college",
)

SYNONYMS: dict[str, frozenset[str]] = {
    word: frozenset(group.split()) - {word}
    for group in _GROUPS
    for word in group.split()
}
