import base64
from dataclasses import dataclass
import hashlib
import hmac
import os
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import get_settings

ENCRYPTION_VERSION = "aes-256-gcm-envelope-v1"
NONCE_SIZE_BYTES = 12
KEY_SIZE_BYTES = 32


class IntegrityVerificationError(Exception):
    """Raised when AES-GCM authentication or SHA-256 verification fails."""


@dataclass(frozen=True)
class EncryptedEnvelope:
    ciphertext: bytes
    file_nonce_b64: str
    wrapped_dek_b64: str
    dek_nonce_b64: str
    sha256_hash: str
    encryption_version: str = ENCRYPTION_VERSION


class EncryptionService:
    """Envelope encryption service using AES-256-GCM with per-document DEKs wrapped by a master KEK."""

    def __init__(self, master_key_b64: str | None = None) -> None:
        key_b64 = master_key_b64 or get_settings().MASTER_ENCRYPTION_KEY
        raw_kek = base64.b64decode(key_b64, validate=True)
        if len(raw_kek) != KEY_SIZE_BYTES:
            raise ValueError("Master encryption key must be 32 bytes (256 bits).")
        self._kek = AESGCM(raw_kek)

    @staticmethod
    def compute_sha256(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def encrypt_document(self, plaintext: bytes, document_id: uuid.UUID) -> EncryptedEnvelope:
        """Encrypt document bytes with a fresh per-document DEK and wrap the DEK with the KEK."""
        aad = document_id.bytes
        sha256_hash = self.compute_sha256(plaintext)

        dek = os.urandom(KEY_SIZE_BYTES)
        file_nonce = os.urandom(NONCE_SIZE_BYTES)
        dek_nonce = os.urandom(NONCE_SIZE_BYTES)

        ciphertext = AESGCM(dek).encrypt(file_nonce, plaintext, aad)
        wrapped_dek = self._kek.encrypt(dek_nonce, dek, aad)

        return EncryptedEnvelope(
            ciphertext=ciphertext,
            file_nonce_b64=base64.b64encode(file_nonce).decode("ascii"),
            wrapped_dek_b64=base64.b64encode(wrapped_dek).decode("ascii"),
            dek_nonce_b64=base64.b64encode(dek_nonce).decode("ascii"),
            sha256_hash=sha256_hash,
        )

    def decrypt_and_verify(
        self,
        ciphertext: bytes,
        document_id: uuid.UUID,
        file_nonce_b64: str,
        wrapped_dek_b64: str,
        dek_nonce_b64: str,
        expected_sha256: str,
    ) -> bytes:
        """Unwrap DEK, decrypt ciphertext, and verify both GCM tag and SHA-256 hash."""
        aad = document_id.bytes
        try:
            file_nonce = base64.b64decode(file_nonce_b64, validate=True)
            wrapped_dek = base64.b64decode(wrapped_dek_b64, validate=True)
            dek_nonce = base64.b64decode(dek_nonce_b64, validate=True)
            dek = self._kek.decrypt(dek_nonce, wrapped_dek, aad)
            plaintext = AESGCM(dek).decrypt(file_nonce, ciphertext, aad)
        except (InvalidTag, ValueError) as exc:
            raise IntegrityVerificationError(
                "Ciphertext authentication failed; file may have been modified or corrupted."
            ) from exc

        actual_sha256 = self.compute_sha256(plaintext)
        if not hmac.compare_digest(actual_sha256, expected_sha256):
            raise IntegrityVerificationError(
                "SHA-256 integrity check failed; decrypted file does not match expected hash."
            )
        return plaintext
