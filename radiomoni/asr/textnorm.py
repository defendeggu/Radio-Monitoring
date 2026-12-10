"""
Text normalisation and token classes for ATC speech recognition scoring.

Reference and hypothesis are brought into the same form before WER/CER:

  * lower case, no punctuation, hyphens as spaces ("x-ray" → "xray")
  * numbers as single digits: "118.1", "one one eight decimal one" and
    "one one eight point one" all become "1 1 8 decimal 1"; "niner", "tree",
    "fife" count as 9, 3, 5; "two thousand" = "2000" = "2 0 0 0"
  * ICAO spelling variants: alfa → alpha, juliet → juliett, whisky → whiskey
  * "FL" → "flight level"

Token classes for separate error rates:

  * number:   digits and "decimal"
  * callsign: ICAO alphabet and airline/agency call signs (Swiss, Edelweiss ...)
"""

import re

DIGITS = {'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'tree': '3', 'four': '4', 'fower': '4',
          'five': '5', 'fife': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9', 'niner': '9'}
TEENS = {'ten': '1 0', 'eleven': '1 1', 'twelve': '1 2', 'thirteen': '1 3', 'fourteen': '1 4', 'fifteen': '1 5',
         'sixteen': '1 6', 'seventeen': '1 7', 'eighteen': '1 8', 'nineteen': '1 9'}
TENS = {'twenty': '2', 'thirty': '3', 'forty': '4', 'fifty': '5', 'sixty': '6', 'seventy': '7', 'eighty': '8',
        'ninety': '9'}
MULTIPLIERS = {'hundred': '0 0', 'thousand': '0 0 0'}
SPELLING = {'alfa': 'alpha', 'juliet': 'juliett', 'whisky': 'whiskey', 'fl': 'flight level', 'okay': 'ok'}

ICAO_ALPHABET = frozenset('alpha bravo charlie delta echo foxtrot golf hotel india juliett kilo lima mike november '
                          'oscar papa quebec romeo sierra tango uniform victor whiskey xray yankee zulu'.split())
# radiotelephony call signs heard around Swiss airports (extend as needed)
AIRLINE_CALLSIGNS = frozenset('swiss edelweiss easy easyjet helvetic rega lufthansa speedbird austrian '
                              'airfrance france klm brussels condor eurowings ryanair scandinavian tap iberia '
                              'alitalia ita sky skyworld dutch heli helicopter swissair alpine air zimex '
                              'chair fedex ups dhl hemus atlantic emirates qatar turkish lot finnair '
                              'aeroflot oman etihad delta united american'.split())
NUMBER_TOKENS = frozenset({*'0123456789', 'decimal'})

_PUNCT = re.compile(r"[^\w\s.]")
_LETTER_DIGIT = re.compile(r'(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])')
_NUMERIC = re.compile(r'\d+(?:\.\d+)?')


def _split_number(token: str) -> list[str]:
    """'118.1' → ['1', '1', '8', 'decimal', '1']."""
    out: list[str] = []
    for char in token:
        out.append('decimal' if char == '.' else char)
    return out


def normalize(text: str) -> str:
    text = text.lower().replace('x-ray', 'xray').replace('-', ' ').replace("'", '')
    text = _LETTER_DIGIT.sub(' ', _PUNCT.sub(' ', text))      # "fl120" → "fl 120"
    tokens: list[str] = []
    for raw in text.split():
        # dots: decimals inside numbers stay, everything else is punctuation
        if _NUMERIC.fullmatch(raw.strip('.')):
            tokens.extend(_split_number(raw.strip('.')))
            continue
        word = raw.replace('.', '')
        if not word:
            continue
        word = SPELLING.get(word, word)
        tokens.extend(word.split())
    out: list[str] = []
    i = 0
    while i < len(tokens):
        word = tokens[i]
        if word in DIGITS:
            out.append(DIGITS[word])
        elif word in TEENS:
            out.extend(TEENS[word].split())
        elif word in TENS:
            following = tokens[i + 1] if i + 1 < len(tokens) else ''
            if following in DIGITS and DIGITS[following] != '0':
                out.extend([TENS[word], DIGITS[following]])
                i += 1
            else:
                out.extend([TENS[word], '0'])
        elif word in MULTIPLIERS and out and out[-1].isdigit():
            out.extend(MULTIPLIERS[word].split())
        elif word == 'point' and out and out[-1].isdigit() and i + 1 < len(tokens) and \
                (tokens[i + 1] in DIGITS or tokens[i + 1].isdigit()):
            out.append('decimal')          # "one one eight point one", not "holding point"
        else:
            out.append(word)
        i += 1
    return ' '.join(out)


def token_class(token: str) -> str:
    if token in NUMBER_TOKENS:
        return 'number'
    if token in ICAO_ALPHABET or token in AIRLINE_CALLSIGNS:
        return 'callsign'
    return 'word'
