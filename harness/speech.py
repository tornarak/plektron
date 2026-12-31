"""An imputed IPA string to a WAV, through espeak-ng's phoneme input.

A pure function of the string it is given: the same IPA always produces the same bytes
and nothing about the corpus is consulted. The phoneme table maps what `ipa.RULES` can
emit.

WHAT IS BEING SPOKEN. A pronunciation sketch, and evidence of nothing: the IPA is this
edition's own imputation from a keyed form (`ipa.py`), and espeak-ng reads it with no
Chukchi voice, because there is none. The button says so.

WHY THE CLI AND NOT A BINDING. `espeak-ng-python`'s callback hands back as many bytes as
there are *samples* where the PCM is 16-bit: half the audio, misaligned. `espeakng`
returns no bytes and is GPLv3, and a GPLv3 module may not be `import`ed where running the
*binary* as a separate process is arm's length. `scratch/chukchi/web/README.md` has the
full account.

WHY THE PHONEME TABLE IS OURS. `gruut-ipa` emits Kirshenbaum (`s<lat>` for `ɬ`), and
espeak's `[[...]]` reads its own mnemonics: its parser stops at the `<` and silently
discards the rest of the word.

EVERY ROW CARRIES ITS OWN READBACK. espeak will say what it thinks a phoneme string is
(`espeak-ng -v en -q --ipa "[[tS]]"` prints `tʃ`), so `TABLE` records that answer beside
the mnemonic and `test_speech.py` compares it with the installed espeak.
"""

from __future__ import annotations

import io
import shutil
import struct
import subprocess
import unicodedata
import wave
from functools import lru_cache

#: The system binary, driven as `espeak-ng --stdout`. Absent is a supported
#: state: the speaker buttons return 400 and everything else works.
ESPEAK = "espeak-ng"
#: The voice decides how a phoneme is realized, and every row below was verified
#: against this one.
VOICE = "en"
#: Words per minute, 80-500. Slower than espeak's default 175: a pronunciation aid.
SPEED = 120
PITCH = 50        # 0-99
AMPLITUDE = 100   # 0-200
TIMEOUT = 10      # seconds, per synthesis
#: Strings `wav_for` caches.
CACHE = 256
#: A bound on how much one URL can ask for, not a security boundary.
MAX_CHARS = 120

#: `Uweˊlen`, synthesized by `probe`.
PROBE = "uːweːleːn"

# --------------------------------------------------------------------------
# imputed IPA -> espeak-ng phoneme mnemonics
#
# Longest match wins, which is what makes the tie-barred affricates work:
# `t͡ɕ` has to beat `t͡ʃ`'s prefix and both have to beat `t`.

#: The frame every readback below was measured in, and it decides the answer: `d;` reads
#: back as `dʲ` only before a vowel, so one must follow; `n` between two `k`s assimilates
#: to `ŋ`, so no stop may; and the final `k` is what a swallowed row loses.
FRAME_BEFORE = "k"
FRAME_AFTER = "a:k"

#: espeak's en voice inserts an English linking ɹ between a schwa and a following vowel:
#: `q@:u:` comes out `qəːɹuː` (the `-qäi`/`-qäu` ending). `_`, a zero-length pause,
#: suppresses it and adds nothing audible.
LINK_BREAK = "_"
_SCHWA = ("@", "@:")
_VOWEL_INITIAL = tuple("aeiouAEIOU@")

#: symbol -> (espeak mnemonic, what espeak reads that mnemonic back as inside
#: `FRAME`).
#:
#: **The second half is the witness**: the answer espeak actually gave (`spoken`), never a
#: symbol someone hoped it matched. Where it differs from the key the row is lossy (`ʉ` ->
#: `u`) or merely notational (`t͡ʃ` -> `tʃ`, no tie bar).
TABLE: dict[str, tuple[str, str]] = {
    # -- affricates first: tie bar is U+0361, and the palatals are longer ---
    "t͡ɕ": ("tS;", "tɕ"),
    "d͡ʑ": ("dZ;", "dʑ"),
    "t͡ʃ": ("tS", "tʃ"),
    "d͡ʒ": ("dZ", "dʒ"),

    # -- diphthongs, before their first elements --------------------------
    # espeak writes the off-glide as a lax vowel where this edition writes it
    # non-syllabic; same two segments, two notations.
    "e̯iˀ": ("eI?", "eɪʔ"),   # the rising diphthong, always glottalized
    "ai̯": ("aI", "aɪ"),
    "ei̯": ("eI", "eɪ"),
    "ɔi̯": ("OI", "ɔɪ"),
    "au̯": ("aU", "aʊ"),

    # -- vowels -----------------------------------------------------------
    # The plain five are long in this notation, so the length is in the row.
    "aː": ("a:", "aː"),
    "eː": ("e:", "eː"),
    "iː": ("i:", "iː"),
    "uː": ("u:", "uː"),
    "ɔ": ("O", "ɔ"),
    "əː": ("@:", "əː"),
    "ɛː": ("E:", "ɛː"),
    "o̝ː": ("o:", "oː"),    # ɵ -- espeak has no raised o, so the raising is lost
    "ə": ("@", "ə"),       # ᴀ ᴇ ɪ, the obscure series, all one vowel
    "e": ("e", "e"),
    "ʉ": ("u", "u"),       # ŭ -- espeak's en has no ʉ; nearest rounded high

    # -- consonants -------------------------------------------------------
    "ʔ": ("?", "ʔ"),
    "ɣ": ("Q", "ɣ"),
    "ŋ": ("N", "ŋ"),
    "q": ("q", "q"),
    "β": ("B", "β"),          # v is bilabial here, not labiodental
    "ɬʲ": ("l#", "ɬ"),        # ʟ -- espeak's Welsh `ll`; palatalization lost
    "ɮʲ": ("l", "l"),         # ʟ̣ -- no voiced lateral fricative in this voice
    "ɡ": ("g", "ɡ"),          # the p. 10 key's plain g, a loanword sort
    "dʲ": ("d;", "dʲ"),
    "tʲ": ("t;", "tʲ"),
    "nʲ": ("n;", "nʲ"),
    "sʲ": ("s", "s"),         # espeak's `s;` is ʂ in this voice, a different
                              # claim; the plain s drops the palatalization
    "xʲ": ("C", "ç"),         # the *ich* of the p. 10 key
    # `R` and not `r`, which the en voice reads as the English approximant ɹ before a
    # vowel, though in isolation it reads back as `r`. Nor `r^`, which swallows what
    # comes after.
    "r": ("R", "r"),
    "r̪": ("R", "r"),         # ř -- the dental articulation is lost
    "ʁ": ('Q"', "ʁ"),
    "l̠": ("l", "l"),         # ḷ -- where the tongue touches is lost
    "ʃ": ("S", "ʃ"),
    "ʒ": ("Z", "ʒ"),
    "b": ("b", "b"), "d": ("d", "d"), "h": ("h", "h"), "j": ("j", "j"),
    "k": ("k", "k"), "l": ("l", "l"), "m": ("m", "m"), "n": ("n", "n"),
    "p": ("p", "p"), "s": ("s", "s"), "t": ("t", "t"), "w": ("w", "w"),
    "x": ("x", "x"),

    # -- aspiration on the preceding segment (`ipa.ASPIRATE`) --------------
    # Lossy: espeak has no aspiration diacritic, so this is a full `h` after the segment
    # it belongs to. That is what Bogoras wrote (`lh`, `čh`, `th`); dropping it would say
    # a word the page does not spell.
    "ʰ": ("h", "h"),

    # -- standing length, from a macron over an already-long vowel ---------
    # espeak has no overlong, so this adds nothing audible. Kept as a row so that
    # `to_espeak` does not report the macron as dropped.
    "ː": (":", "ː"),
}

# NFD both sides: the corpus is NFD and a source file is whatever the keyboard emitted.
TABLE = {unicodedata.normalize("NFD", k):
         (m, unicodedata.normalize("NFD", said))
         for k, (m, said) in TABLE.items()}

PHONEMES = {k: m for k, (m, _said) in TABLE.items()}

_KEYS_MAX = max(len(k) for k in PHONEMES)


class Unspeakable(ValueError):
    """The string is not something espeak can be asked to say."""


def to_espeak(ipa: str) -> tuple[str, list[str]]:
    """IPA to an espeak phoneme string, plus whatever was dropped.

    Anything not in the table is dropped, never passed through. A partial imputation
    (`ipa.py`) carries characters it could not resolve, and espeak's parser would truncate
    the word at one. It also keeps the subprocess call safe: the string handed to espeak
    is assembled only from values in `PHONEMES`, never from the URL.
    """
    ipa = unicodedata.normalize("NFD", ipa)
    out: list[str] = []
    dropped: list[str] = []
    i = 0
    while i < len(ipa):
        for n in range(min(_KEYS_MAX, len(ipa) - i), 0, -1):
            if (key := ipa[i:i + n]) in PHONEMES:
                mnemonic = PHONEMES[key]
                if out and out[-1] in _SCHWA \
                        and mnemonic.startswith(_VOWEL_INITIAL):
                    out.append(LINK_BREAK)
                out.append(mnemonic)
                i += n
                break
        else:
            if not ipa[i].isspace():
                dropped.append(ipa[i])
            i += 1
    return "".join(out), dropped


def _riff_pcm(raw: bytes) -> tuple[bytes, int, int, int]:
    """The samples out of espeak's streaming WAV, with the format it declares.

    `--stdout` cannot know the length in advance and writes placeholder sizes, which `wave`
    would believe. So the chunks are walked here and the data runs to EOF, whatever size
    it declares.
    """
    if raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise Unspeakable("espeak-ng did not return a WAV")
    channels = sampwidth = rate = None
    pos = 12
    while pos + 8 <= len(raw):
        cid = raw[pos:pos + 4]
        size = struct.unpack("<I", raw[pos + 4:pos + 8])[0]
        body = pos + 8
        if cid == b"fmt ":
            _fmt, channels, rate, _bps, _align, bits = struct.unpack(
                "<HHIIHH", raw[body:body + 16])
            sampwidth = bits // 8
        elif cid == b"data":
            data = raw[body:]
            if channels is None:
                raise Unspeakable("WAV had no fmt chunk before its data")
            usable = len(data) - len(data) % (channels * sampwidth)
            return data[:usable], channels, sampwidth, rate
        pos = body + size + (size & 1)
    raise Unspeakable("WAV had no data chunk")


@lru_cache(maxsize=CACHE)
def wav_for(ipa: str) -> bytes:
    """A complete RIFF/WAVE file for one imputed IPA string, or `Unspeakable`."""
    ipa = ipa.strip().strip("/[]")
    if not ipa:
        raise Unspeakable("empty")
    if len(ipa) > MAX_CHARS:
        raise Unspeakable(f"longer than {MAX_CHARS} characters")

    phonemes, _dropped = to_espeak(ipa)
    if not phonemes:
        raise Unspeakable("nothing in it maps to a phoneme")

    exe = shutil.which(ESPEAK)
    if exe is None:
        raise Unspeakable(f"{ESPEAK} is not on PATH")
    # An argument list, never a shell string.
    cmd = [exe, "--stdout", "-v", VOICE, "-s", str(SPEED), "-p", str(PITCH),
           "-a", str(AMPLITUDE), f"[[{phonemes}]]"]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=TIMEOUT,
                              check=True)
    except subprocess.TimeoutExpired as exc:
        raise Unspeakable("espeak-ng timed out") from exc
    except subprocess.CalledProcessError as exc:
        raise Unspeakable(f"espeak-ng failed: {exc.stderr[:200]!r}") from exc

    pcm, channels, sampwidth, rate = _riff_pcm(proc.stdout)
    if not pcm:
        raise Unspeakable("espeak produced no audio")

    # Rewritten, so the file declares its real length instead of espeak's placeholder.
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(sampwidth)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def framed(mnemonic: str) -> str:
    """One mnemonic inside the frame, ready to be read back, with the link break where
    `to_espeak` would put one."""
    link = LINK_BREAK if mnemonic in _SCHWA else ""
    return FRAME_BEFORE + mnemonic + link + FRAME_AFTER


def spoken(phonemes: str) -> str:
    """What espeak says a phoneme string is, in IPA. The round-trip witness."""
    exe = shutil.which(ESPEAK)
    if exe is None:
        raise Unspeakable(f"{ESPEAK} is not on PATH")
    proc = subprocess.run(
        [exe, "-v", VOICE, "-q", "--ipa", f"[[{phonemes}]]"],
        capture_output=True, text=True, timeout=TIMEOUT, check=True)
    # espeak marks primary stress on a bare phoneme string, which is an artifact.
    return unicodedata.normalize("NFD", proc.stdout.strip().replace("ˈ", ""))


def probe() -> str:
    """One line for a startup report. Synthesizes, so it also proves espeak-ng
    is installed and the phoneme path works."""
    try:
        data = wav_for(PROBE)
        w = wave.open(io.BytesIO(data))
        secs = w.getnframes() / w.getframerate()
    except Exception as exc:
        return f"unavailable — {type(exc).__name__}: {exc}"
    return (f"ok — {len(PHONEMES)} phonemes, {SPEED} wpm; /{PROBE}/ -> "
            f"{secs:.2f}s at {w.getframerate()} Hz, cache {CACHE}")
