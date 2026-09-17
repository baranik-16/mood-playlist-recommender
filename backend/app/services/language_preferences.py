from __future__ import annotations

import re
from enum import StrEnum


class MusicLanguage(StrEnum):
    english = "english"
    tamil = "tamil"
    telugu = "telugu"
    hindi = "hindi"


LANGUAGE_LABELS: dict[str, str] = {
    MusicLanguage.english.value: "English",
    MusicLanguage.tamil.value: "Tamil",
    MusicLanguage.telugu.value: "Telugu",
    MusicLanguage.hindi.value: "Hindi",
}

# These aliases are intentionally explicit instead of attempting full natural-
# language identification. The mood model still receives the user's complete
# text; this detector only answers the music-language intent question.
LANGUAGE_ALIASES: dict[MusicLanguage, tuple[str, ...]] = {
    MusicLanguage.english: ("english", "english songs", "english music"),
    MusicLanguage.tamil: (
        "tamil",
        "tamizh",
        "தமிழ்",
        "தமிழ் பாடல்",
        "தமிழ் பாடல்கள்",
        "kollywood",
    ),
    MusicLanguage.telugu: (
        "telugu",
        "తెలుగు",
        "తెలుగు పాట",
        "తెలుగు పాటలు",
        "tollywood",
    ),
    MusicLanguage.hindi: (
        "hindi",
        "हिंदी",
        "हिन्दी",
        "bollywood",
        "hindi songs",
    ),
}


def detect_requested_languages(text: str) -> list[MusicLanguage]:
    """Detect an explicit music-language request in free-form mood text.

    Examples:
      "I want sad Tamil songs" -> [MusicLanguage.tamil]
      "Tamil and Hindi songs" -> [MusicLanguage.tamil, MusicLanguage.hindi]

    The function is deliberately conservative: it only triggers on an explicit
    language/industry alias so ordinary mood text does not accidentally become a
    hard regional-language filter.
    """

    normalized = re.sub(r"\s+", " ", text.lower()).strip()
    detected: list[MusicLanguage] = []

    for language, aliases in LANGUAGE_ALIASES.items():
        for alias in aliases:
            # Unicode-safe boundary approximation: aliases containing non-ASCII
            # text are checked directly, while Latin aliases use token boundaries.
            if any(ord(ch) > 127 for ch in alias):
                matched = alias in normalized
            else:
                matched = re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", normalized) is not None
            if matched:
                detected.append(language)
                break

    return detected


def normalize_languages(values: list[str] | None) -> list[MusicLanguage]:
    if not values:
        return []
    output: list[MusicLanguage] = []
    for value in values:
        try:
            language = MusicLanguage(value.lower())
        except (ValueError, AttributeError):
            continue
        if language not in output:
            output.append(language)
    return output
