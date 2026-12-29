"""Classical cryptography engines and heuristic detection for Odyssey Security Lab."""

from odyssey.crypto.atbash import AtbashCipher
from odyssey.crypto.baconian import BaconianCipher
from odyssey.crypto.base import Cipher
from odyssey.crypto.caesar import CaesarCipher, ROT13Cipher
from odyssey.crypto.detector import (
    ENGLISH_LETTER_FREQUENCIES,
    compute_index_of_coincidence,
    compute_letter_frequencies,
    detect_cipher,
    estimate_vigenere_key_length,
)
from odyssey.crypto.registry import SUPPORTED_CIPHERS, create_cipher, create_cipher_from_metadata
from odyssey.crypto.substitution import SubstitutionCipher
from odyssey.crypto.vigenere import VigenereCipher

__all__ = [
    "AtbashCipher",
    "BaconianCipher",
    "CaesarCipher",
    "Cipher",
    "ENGLISH_LETTER_FREQUENCIES",
    "ROT13Cipher",
    "SUPPORTED_CIPHERS",
    "SubstitutionCipher",
    "VigenereCipher",
    "compute_index_of_coincidence",
    "compute_letter_frequencies",
    "create_cipher",
    "create_cipher_from_metadata",
    "detect_cipher",
    "estimate_vigenere_key_length",
]
