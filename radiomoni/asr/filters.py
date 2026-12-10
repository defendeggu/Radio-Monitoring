"""
Hallucination guard: decide per Whisper segment whether to keep its text.

Whisper invents text on noise ("Thanks for watching", endless repetitions,
the prompt read back). A segment is rejected when

  * no_speech_prob > no_speech_max and avg_logprob < logprob_min (probably no speech),
  * avg_logprob < logprob_floor (the model is very unsure),
  * compression_ratio > compression_max (repetitions),
  * it contains a phrase of the hallucination list (whole words, case and
    punctuation ignored), or
  * it is a piece of the prompt read back (10 or more words in a row).

Rejected segments are not lost: the result lists them with the reason.
"""

import re
from typing import Any, Optional

from radiomoni.asr.profile import AtcProfile

# a segment is a prompt echo when at least this many words appear in the prompt in a row
# (shorter overlaps are normal: the prompt is written like real radio traffic)
PROMPT_ECHO_WORDS = 10
_WORDS = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")


def words(text: str) -> list[str]:
    return _WORDS.findall(text.lower())


def _contains(haystack: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return n > 0 and any(haystack[i:i + n] == needle for i in range(len(haystack) - n + 1))


def rejection_reason(segment: Any, profile: AtcProfile) -> Optional[str]:
    """Why the segment should be rejected, or None to keep it."""
    text_words = words(segment.text)
    if not text_words:
        return 'empty'
    avg_logprob = float(segment.avg_logprob)
    if float(segment.no_speech_prob) > profile.no_speech_max and avg_logprob < profile.logprob_min:
        return 'no_speech'
    if avg_logprob < profile.logprob_floor:
        return 'low_confidence'
    if float(segment.compression_ratio) > profile.compression_max:
        return 'repetition'
    for phrase in profile.hallucinations:
        if _contains(text_words, words(phrase)):
            return 'hallucination'
    if profile.prompt and len(text_words) >= PROMPT_ECHO_WORDS and _contains(words(profile.prompt), text_words):
        return 'prompt_echo'
    return None
