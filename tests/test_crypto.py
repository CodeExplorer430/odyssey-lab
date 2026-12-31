"""Tests for classical ciphers (Caesar/ROT13, Atbash, Baconian, Substitution) and detector."""

from __future__ import annotations

import pytest

from odyssey.crypto import (
    AtbashCipher,
    BaconianCipher,
    CaesarCipher,
    ROT13Cipher,
    SubstitutionCipher,
    VigenereCipher,
    compute_index_of_coincidence,
    compute_letter_frequencies,
    create_cipher,
    create_cipher_from_metadata,
    detect_cipher,
    estimate_vigenere_key_length,
)

SAMPLE_TEXT = (
    "National Teachers College - Information Assurance and Security 1.\n"
    "The quick brown fox jumps over the lazy dog! 2025/2026 #PC7"
)


@pytest.mark.parametrize(
    ("name", "shift", "key"),
    [
        ("rot13", 13, None),
        ("caesar", 5, None),
        ("caesar", 21, None),
        ("atbash", 13, None),
        ("baconian", 13, None),
        ("substitution", 13, "ODYSSEY"),
        ("substitution", 13, "NATIONALTEACHERS"),
        ("vigenere", 13, "ODYSSEY"),
        ("vigenere", 13, "ATHENA"),
    ],
)
def test_cipher_round_trip_and_metadata_reconstruction(
    name: str, shift: int, key: str | None
) -> None:
    cipher = create_cipher(name, shift=shift, key=key)
    encrypted = cipher.encrypt(SAMPLE_TEXT)
    assert encrypted != SAMPLE_TEXT
    assert cipher.decrypt(encrypted) == SAMPLE_TEXT

    rebuilt = create_cipher_from_metadata(cipher.metadata())
    assert rebuilt.decrypt(encrypted) == SAMPLE_TEXT


def test_rot13_and_atbash_are_self_inverse() -> None:
    rot13 = ROT13Cipher()
    atbash = AtbashCipher()
    assert rot13.encrypt(rot13.encrypt(SAMPLE_TEXT)) == SAMPLE_TEXT
    assert atbash.encrypt(atbash.encrypt(SAMPLE_TEXT)) == SAMPLE_TEXT


def test_invalid_cipher_inputs_raise() -> None:
    with pytest.raises(ValueError, match="multiple of 26"):
        CaesarCipher(shift=26)
    with pytest.raises(ValueError, match="integer"):
        CaesarCipher(shift=True)
    with pytest.raises(ValueError, match="ASCII letter"):
        SubstitutionCipher(key="12345!")
    with pytest.raises(ValueError, match="identity"):
        SubstitutionCipher(key="ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    with pytest.raises(ValueError, match="at least two"):
        VigenereCipher(key="X")
    with pytest.raises(ValueError, match="no-op"):
        VigenereCipher(key="AAAA")
    with pytest.raises(ValueError, match="Unsupported cipher"):
        create_cipher("aes256")

    # Malformed huge hex escape must not raise OverflowError
    huge_hex_escape = "~999999999999999999999999999"
    assert BaconianCipher().decrypt(huge_hex_escape) == huge_hex_escape


def test_heuristic_detector_identifies_rot13_caesar_atbash_baconian() -> None:
    english = (
        "This educational cybersecurity report explains how classical ciphers transform "
        "plaintext messages and how an antivirus scanner detects suspicious encrypted files."
    )
    assert detect_cipher(english).detected is False

    rot13_res = detect_cipher(ROT13Cipher().encrypt(english))
    assert rot13_res.detected is True
    assert rot13_res.cipher_name == "rot13"
    assert rot13_res.suggested_params.get("shift") == 13

    caesar_res = detect_cipher(CaesarCipher(shift=7).encrypt(english))
    assert caesar_res.detected is True
    assert caesar_res.cipher_name == "caesar"
    assert caesar_res.suggested_params.get("shift") == 7

    atbash_res = detect_cipher(AtbashCipher().encrypt(english))
    assert atbash_res.detected is True
    assert atbash_res.cipher_name == "atbash"

    bacon_res = detect_cipher(BaconianCipher().encrypt("Hello Security Lab"))
    assert bacon_res.detected is True
    assert bacon_res.cipher_name == "baconian"


def test_heuristic_detector_ignores_short_strings() -> None:
    assert detect_cipher("short text").detected is False


def test_index_of_coincidence_frequencies_and_vigenere_detection() -> None:
    passage = (
        "Sing to me of the man, Muse, the man of twists and turns driven time and again "
        "off course once he had plundered the hallowed heights of Troy. "
        "Odyssey Security Lab demonstrates classical ciphers and frequency cryptanalysis."
    )
    plain_ioc = compute_index_of_coincidence(passage)
    assert plain_ioc > 0.055

    vig_ct = VigenereCipher(key="ODYSSEY").encrypt(passage)
    vig_ioc = compute_index_of_coincidence(vig_ct)
    assert 0.032 <= vig_ioc <= 0.055

    freqs = compute_letter_frequencies(passage)
    assert len(freqs) == 26
    assert abs(sum(freqs.values()) - 1.0) < 1e-6

    det = detect_cipher(vig_ct)
    assert det.detected is True
    assert det.cipher_name == "vigenere"
    assert isinstance(det.suggested_params.get("estimated_key_length"), int)

    est_k, col_ioc = estimate_vigenere_key_length(
        VigenereCipher(key="ODYSSEY").encrypt(passage * 3)
    )
    assert est_k == 7
    assert col_ioc > 0.05

    sub_ct = SubstitutionCipher(key="ODYSSEY").encrypt(passage)
    assert abs(compute_index_of_coincidence(sub_ct) - plain_ioc) < 1e-9
    sub_res = detect_cipher(sub_ct)
    assert sub_res.detected is True
    assert sub_res.cipher_name == "substitution"


def test_detector_handles_pdf_ligatures_short_vigenere_and_surrogates() -> None:
    # PDF ligatures ('ﬁ', 'ﬂ', 'ﬀ') and German 'ß' must never raise KeyError
    ligature_text = "Official ﬁle ﬂow ﬀ ﬃ ﬄ straße analysis for Odyssey Security Lab"
    freqs = compute_letter_frequencies(ligature_text)
    assert len(freqs) == 26
    assert abs(sum(freqs.values()) - 1.0) < 1e-6
    assert compute_index_of_coincidence(ligature_text) > 0.0

    # estimate_vigenere_key_length with max_length < 2 must return (0, 0.0) cleanly
    assert estimate_vigenere_key_length(ligature_text * 5, max_length=1) == (0, 0.0)

    # 2-letter Vigenere ciphertext must classify as vigenere (not shadowed by substitution)
    passage = (
        "Sing to me of the man, Muse, the man of twists and turns driven time and again "
        "off course once he had plundered the hallowed heights of Troy. "
        "Information assurance teaches defenders how layered detection controls protect "
        "critical institutional documents against unauthorized modification and tampering. "
        "Statistical frequency analysis and Friedman index of coincidence reveal structural "
        "weaknesses in classical monoalphabetic and polyalphabetic classroom encryption."
    )
    vig2 = VigenereCipher(key="OK").encrypt(passage)
    res2 = detect_cipher(vig2)
    assert res2.detected is True
    assert res2.cipher_name == "vigenere"
    assert res2.suggested_params.get("estimated_key_length") == 2

    # Baconian must reject UTF-16 surrogate codepoints safely
    surrogate_escape = "~d800"
    assert BaconianCipher().decrypt(surrogate_escape) == surrogate_escape


def test_histogram_detector_all_caesar_shifts_and_vigenere_table_parity() -> None:
    passage = (
        "This educational cybersecurity report explains how classical ciphers transform "
        "plaintext messages and how an antivirus scanner detects suspicious encrypted data "
        "files inside an authorized National Teachers College academic sandbox."
    )
    for shift in (1, 5, 13, 19, 25):
        ct = CaesarCipher(shift=shift).encrypt(passage)
        det = detect_cipher(ct)
        assert det.detected is True
        expected_name = "rot13" if shift == 13 else "caesar"
        assert det.cipher_name == expected_name
        assert det.suggested_params.get("shift") == shift

    # Precomputed Vigenere lookup table preserves exact mixed case, digits, and punctuation
    vig = VigenereCipher(key="ODYSSEY")
    sample = "Hello, Odyssey Lab 2026! [A-Z / a-z] 100% lossless."
    enc = vig.encrypt(sample)
    assert enc != sample
    assert vig.decrypt(enc) == sample
