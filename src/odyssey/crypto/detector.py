"""Heuristic cipher detector, letter frequencies, and Index of Coincidence."""

from __future__ import annotations

import re

from odyssey.crypto.atbash import AtbashCipher
from odyssey.crypto.baconian import BaconianCipher
from odyssey.crypto.caesar import CaesarCipher
from odyssey.models import CipherDetectionResult

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# Standard English relative letter frequencies (A..Z)
ENGLISH_LETTER_FREQUENCIES: dict[str, float] = {
    "A": 0.08167,
    "B": 0.01492,
    "C": 0.02782,
    "D": 0.04253,
    "E": 0.12702,
    "F": 0.02228,
    "G": 0.02015,
    "H": 0.06094,
    "I": 0.06966,
    "J": 0.00153,
    "K": 0.00772,
    "L": 0.04025,
    "M": 0.02406,
    "N": 0.06749,
    "O": 0.07507,
    "P": 0.01929,
    "Q": 0.00095,
    "R": 0.05987,
    "S": 0.06327,
    "T": 0.09056,
    "U": 0.02758,
    "V": 0.00978,
    "W": 0.02360,
    "X": 0.00150,
    "Y": 0.01974,
    "Z": 0.00074,
}
_ENGLISH_FREQ_TUPLE: tuple[float, ...] = tuple(ENGLISH_LETTER_FREQUENCIES[ch] for ch in _ALPHABET)

_COMMON_WORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "for",
        "that",
        "with",
        "this",
        "from",
        "have",
        "educational",
        "security",
        "file",
        "notes",
        "project",
        "college",
        "virus",
        "antivirus",
        "hello",
        "world",
        "data",
        "test",
        "cybersecurity",
        "analysis",
        "encryption",
        "malware",
        "report",
    }
)

_BACONIAN_TOKEN_RE = re.compile(r"^(?:[AB]{5}|[ab]{5}|~[0-9a-fA-F]+)$")
_WORD_RE = re.compile(r"[a-z]{3,}")
_HEURISTIC_SAMPLE_CHARS = 16384


def _letter_histogram(text: str) -> tuple[list[int], int]:
    """Count uppercase ASCII A..Z letters in a single O(N) pass (skips ligatures like 'ß')."""
    counts = [0] * 26
    total = 0
    for ch in text:
        code = ord(ch)
        if 65 <= code <= 90:
            counts[code - 65] += 1
            total += 1
        elif 97 <= code <= 122:
            counts[code - 97] += 1
            total += 1
    return counts, total


def _extract_ascii_letters(text: str) -> list[str]:
    """Return uppercase ASCII A..Z letters only (avoids multi-char ligatures like 'ß'/'ﬁ')."""
    return [ch.upper() for ch in text if ch.isascii() and ch.isalpha()]


def compute_letter_frequencies(text: str) -> dict[str, float]:
    """Return normalized A..Z frequency distribution (0.0..1.0) for text."""
    counts, total = _letter_histogram(text)
    if total == 0:
        return dict.fromkeys(_ALPHABET, 0.0)
    return {_ALPHABET[i]: counts[i] / total for i in range(26)}


def _ioc_from_counts(counts: list[int], total: int) -> float:
    if total < 2:
        return 0.0
    numerator = sum(c * (c - 1) for c in counts)
    return numerator / (total * (total - 1))


def compute_index_of_coincidence(text: str) -> float:
    """Compute Friedman's Index of Coincidence (English ~0.067, random ~0.038)."""
    counts, n = _letter_histogram(text)
    return _ioc_from_counts(counts, n)


def estimate_vigenere_key_length(text: str, max_length: int = 12) -> tuple[int, float]:
    """Estimate Vigenere key length via Friedman mean column Index of Coincidence."""
    letters = _extract_ascii_letters(text)
    if max_length < 2 or len(letters) < 24:
        return 0, 0.0
    upper_k = min(max_length, max(2, len(letters) // 6))
    scores: list[tuple[int, float]] = []
    for k in range(2, upper_k + 1):
        cosets = ["".join(letters[i::k]) for i in range(k)]
        mean_ioc = sum(compute_index_of_coincidence(c) for c in cosets) / k
        scores.append((k, mean_ioc))
    best_k, best_ioc = max(scores, key=lambda item: item[1])
    # Prefer the smallest divisor whose column IoC is close to the peak (avoids 2k/3k multiples)
    for k, mean_ioc in scores:
        if k < best_k and best_k % k == 0 and (best_ioc - mean_ioc) <= 0.004:
            best_k, best_ioc = k, mean_ioc
            break
    return best_k, round(best_ioc, 4)


def _chi_squared_from_counts(
    counts: list[int],
    total: int,
    *,
    shift: int = 0,
    reverse: bool = False,
) -> float:
    """Score English chi-squared distance directly from a 26-letter histogram in O(26)."""
    if total == 0:
        return float("inf")
    score = 0.0
    for i, expected_ratio in enumerate(_ENGLISH_FREQ_TUPLE):
        expected = total * expected_ratio
        observed = counts[25 - i] if reverse else counts[(i + shift) % 26]
        diff = observed - expected
        score += (diff * diff) / expected
    return score


def _common_word_hits(text: str) -> int:
    """Count occurrences of common English/domain words in candidate text."""
    return sum(1 for word in _WORD_RE.findall(text.lower()) if word in _COMMON_WORDS)


def _detect_baconian(text: str) -> CipherDetectionResult | None:
    tokens = text.strip().split()
    if len(tokens) < 6:
        return None
    ab_tokens = sum(1 for tok in tokens if len(tok) == 5 and set(tok.upper()) <= {"A", "B"})
    valid_tokens = sum(1 for tok in tokens if _BACONIAN_TOKEN_RE.match(tok))
    if ab_tokens >= 4 and (valid_tokens / len(tokens)) >= 0.8:
        decoded = BaconianCipher().decrypt(text)
        return CipherDetectionResult(
            detected=True,
            cipher_name="baconian",
            confidence=0.95,
            suggested_params={},
            sample_preview=decoded[:120],
        )
    return None


def detect_cipher(text: str, min_letters: int = 24) -> CipherDetectionResult:
    """Heuristically identify Baconian, Atbash, ROT13, Caesar, or polyalphabetic text."""
    sample = text[:_HEURISTIC_SAMPLE_CHARS]
    baconian = _detect_baconian(sample)
    if baconian is not None:
        return baconian

    counts, alpha_count = _letter_histogram(sample)
    if alpha_count < min_letters:
        return CipherDetectionResult(detected=False)

    baseline_chi = _chi_squared_from_counts(counts, alpha_count)
    baseline_words = _common_word_hits(sample)

    best_name: str | None = None
    best_shift = 0
    best_chi = baseline_chi

    atbash_chi = _chi_squared_from_counts(counts, alpha_count, reverse=True)
    if atbash_chi < best_chi:
        best_name = "atbash"
        best_chi = atbash_chi

    for shift in range(1, 26):
        cand_chi = _chi_squared_from_counts(counts, alpha_count, shift=shift)
        if cand_chi < best_chi:
            best_name = "rot13" if shift == 13 else "caesar"
            best_shift = shift
            best_chi = cand_chi

    if best_name is not None:
        decoded = (
            AtbashCipher().decrypt(sample)
            if best_name == "atbash"
            else CaesarCipher(shift=best_shift).decrypt(sample)
        )
        best_params: dict[str, object] = {} if best_name == "atbash" else {"shift": best_shift}
        best_words = _common_word_hits(decoded)
        improvement_ratio = baseline_chi / max(best_chi, 1e-6)
        word_gain = best_words - baseline_words
        looks_english = best_chi <= max(65.0, alpha_count * 0.65)
        if (improvement_ratio >= 2.0 and looks_english) or (
            improvement_ratio >= 1.5
            and word_gain >= 2
            and best_chi <= max(110.0, alpha_count * 1.0)
        ):
            confidence = min(0.99, round(0.55 + 0.1 * min(improvement_ratio, 4.0), 2))
            return CipherDetectionResult(
                detected=True,
                cipher_name=best_name,
                confidence=confidence,
                suggested_params=best_params,
                sample_preview=decoded[:120],
            )

    ioc = _ioc_from_counts(counts, alpha_count)

    # Disambiguate short-key Vigenere (e.g. 2-letter key, IoC ~0.052) from substitution
    if alpha_count >= 60 and baseline_words <= 1 and 0.048 <= ioc <= 0.058 and baseline_chi > 70.0:
        est_k, col_ioc = estimate_vigenere_key_length(sample)
        if est_k >= 2 and (col_ioc - ioc) >= 0.008:
            return CipherDetectionResult(
                detected=True,
                cipher_name="vigenere",
                confidence=0.74,
                suggested_params={
                    "index_of_coincidence": round(ioc, 4),
                    "estimated_key_length": est_k,
                    "column_ioc": col_ioc,
                },
                sample_preview="(polyalphabetic ciphertext — key required for decryption)",
            )

    # Check monoalphabetic substitution: English-like IoC, high chi-squared, non-English words
    if alpha_count >= 50 and ioc >= 0.052 and baseline_chi > 90.0 and baseline_words <= 1:
        return CipherDetectionResult(
            detected=True,
            cipher_name="substitution",
            confidence=0.78,
            suggested_params={
                "index_of_coincidence": round(ioc, 4),
                "chi_squared": round(baseline_chi, 1),
            },
            sample_preview="(monoalphabetic substitution — preserves letter multiplicities)",
        )

    # Check polyalphabetic (Vigenere-like) flattened frequency signature via IoC
    if alpha_count >= 60 and baseline_words <= 1 and 0.032 <= ioc <= 0.055 and baseline_chi > 70.0:
        est_k, col_ioc = estimate_vigenere_key_length(sample)
        params: dict[str, object] = {"index_of_coincidence": round(ioc, 4)}
        if est_k >= 2:
            params["estimated_key_length"] = est_k
            params["column_ioc"] = col_ioc
        return CipherDetectionResult(
            detected=True,
            cipher_name="vigenere",
            confidence=0.72,
            suggested_params=params,
            sample_preview="(polyalphabetic ciphertext — key required for decryption)",
        )

    return CipherDetectionResult(detected=False)
