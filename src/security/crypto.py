"""AES-256-GCM authenticated encryption at rest with key rotation support.

Uses the standard `cryptography` library (`AESGCM`). Never implements custom
cryptographic primitives.

Envelope format (versioned & self-describing):
    enc:v1:<key_id>:<base64url_nonce>:<base64url_ciphertext_and_tag>

- Key size: strictly 256 bits (32 bytes), loaded exclusively from env vars.
- Nonce size: strictly 96 bits (12 bytes), generated via `os.urandom(12)` for
  every encryption operation, with an in-process per-key duplicate guard.
- Associated data (AAD): binds the envelope prefix (`enc:v1:<key_id>`) plus
  optional caller-supplied context bytes to prevent ciphertext/key-id swaps.
- Key rotation: supports one active encryption key plus zero or more legacy
  decryption-only keys via `ENCRYPTION_LEGACY_KEYS`.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import secrets
import threading
from collections import deque
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ENVELOPE_PREFIX = "enc:v1"
AES_256_KEY_BYTES = 32
GCM_NONCE_BYTES = 12
_MAX_TRACKED_NONCES_PER_KEY = 100_000


class KeyConfigurationError(ValueError):
    """Raised when encryption keys are missing, malformed, or wrong length."""


class DecryptionError(ValueError):
    """Raised when ciphertext is malformed, tampered, or uses an unknown key."""


class NonceReuseError(RuntimeError):
    """Raised if a duplicate nonce is ever detected for the same key."""


def generate_key_b64() -> str:
    """Generate a cryptographically secure 256-bit key encoded as base64url."""
    return base64.urlsafe_b64encode(secrets.token_bytes(AES_256_KEY_BYTES)).decode("ascii")


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode((data + padding).encode("ascii"))
    except (binascii.Error, ValueError, UnicodeEncodeError) as exc:
        raise DecryptionError("Invalid base64url encoding in encrypted payload.") from exc


def _decode_key_material(raw_value: str, label: str) -> bytes:
    """Decode a base64 / base64url / hex 256-bit key and validate exact length."""
    cleaned = raw_value.strip()
    if not cleaned:
        raise KeyConfigurationError(f"{label} must not be empty.")

    # Support 64-char hex or base64/base64url encoded 32-byte keys
    if len(cleaned) == AES_256_KEY_BYTES * 2:
        try:
            key = bytes.fromhex(cleaned)
            if len(key) == AES_256_KEY_BYTES:
                return key
        except ValueError:
            pass

    padded = cleaned + "=" * (-len(cleaned) % 4)
    try:
        key = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, ValueError, UnicodeEncodeError) as exc:
        raise KeyConfigurationError(
            f"{label} must be a valid base64url or 64-char hex 256-bit key."
        ) from exc

    if len(key) != AES_256_KEY_BYTES:
        raise KeyConfigurationError(
            f"{label} must decode to exactly {AES_256_KEY_BYTES} bytes (256 bits); "
            f"got {len(key)} bytes."
        )
    return key


def _parse_legacy_keys(raw_legacy: str | None) -> dict[str, bytes]:
    """Parse `ENCRYPTION_LEGACY_KEYS` from JSON dict or `id1:key1,id2:key2` CSV."""
    if not raw_legacy or not raw_legacy.strip():
        return {}

    text = raw_legacy.strip()
    parsed: dict[str, bytes] = {}

    if text.startswith("{"):
        try:
            mapping = json.loads(text)
        except json.JSONDecodeError as exc:
            raise KeyConfigurationError("ENCRYPTION_LEGACY_KEYS JSON is invalid.") from exc
        if not isinstance(mapping, dict):
            raise KeyConfigurationError("ENCRYPTION_LEGACY_KEYS JSON must be an object.")
        for key_id, key_val in mapping.items():
            if not isinstance(key_id, str) or not key_id.strip() or ":" in key_id:
                raise KeyConfigurationError(f"Invalid legacy key id: {key_id!r}")
            if not isinstance(key_val, str):
                raise KeyConfigurationError(f"Legacy key value for {key_id!r} must be a string.")
            parsed[key_id.strip()] = _decode_key_material(key_val, f"ENCRYPTION_LEGACY_KEYS[{key_id}]")
        return parsed

    for entry in text.split(","):
        item = entry.strip()
        if not item:
            continue
        if ":" not in item:
            raise KeyConfigurationError(
                "ENCRYPTION_LEGACY_KEYS entries must use 'key_id:base64url_key' format."
            )
        key_id, key_val = item.split(":", 1)
        kid = key_id.strip()
        if not kid or " " in kid:
            raise KeyConfigurationError(f"Invalid legacy key id: {kid!r}")
        parsed[kid] = _decode_key_material(key_val, f"ENCRYPTION_LEGACY_KEYS[{kid}]")
    return parsed


@dataclass(frozen=True)
class KeyRing:
    """In-memory key ring holding one active key and optional legacy decrypt keys."""

    active_key_id: str
    keys: dict[str, bytes]

    def __post_init__(self) -> None:
        if not self.active_key_id or ":" in self.active_key_id or " " in self.active_key_id:
            raise KeyConfigurationError(f"Invalid active_key_id: {self.active_key_id!r}")
        if self.active_key_id not in self.keys:
            raise KeyConfigurationError(
                f"Active key id {self.active_key_id!r} is missing from keyring."
            )
        for kid, key in self.keys.items():
            if len(key) != AES_256_KEY_BYTES:
                raise KeyConfigurationError(
                    f"Key {kid!r} must be {AES_256_KEY_BYTES} bytes (256 bits)."
                )

    @property
    def active_key(self) -> bytes:
        return self.keys[self.active_key_id]

    @property
    def key_ids(self) -> tuple[str, ...]:
        return tuple(self.keys.keys())

    @classmethod
    def from_env(
        cls,
        *,
        active_key_id_env: str = "ENCRYPTION_ACTIVE_KEY_ID",
        master_key_env: str = "ENCRYPTION_MASTER_KEY",
        legacy_keys_env: str = "ENCRYPTION_LEGACY_KEYS",
    ) -> KeyRing:
        """Load encryption keyring exclusively from environment variables."""
        active_id = os.getenv(active_key_id_env, "v1").strip() or "v1"
        master_raw = os.getenv(master_key_env)
        if not master_raw:
            raise KeyConfigurationError(
                f"Environment variable {master_key_env} is required for AES-256-GCM encryption. "
                "Generate one with: python -c \"from src.security.crypto import generate_key_b64; print(generate_key_b64())\""
            )
        keys = _parse_legacy_keys(os.getenv(legacy_keys_env))
        keys[active_id] = _decode_key_material(master_raw, master_key_env)
        return cls(active_key_id=active_id, keys=keys)

    def __repr__(self) -> str:
        # Never leak raw key material in logs or tracebacks
        return f"KeyRing(active_key_id={self.active_key_id!r}, key_ids={self.key_ids!r})"


class _NonceTracker:
    """Thread-safe bounded per-key nonce guard to prevent duplicate reuse in-process."""

    def __init__(self, max_per_key: int = _MAX_TRACKED_NONCES_PER_KEY) -> None:
        self._max_per_key = max_per_key
        self._lock = threading.Lock()
        self._sets: dict[str, set[bytes]] = {}
        self._queues: dict[str, deque[bytes]] = {}

    def record_or_raise(self, key_id: str, nonce: bytes) -> None:
        with self._lock:
            seen = self._sets.setdefault(key_id, set())
            queue = self._queues.setdefault(key_id, deque())
            if nonce in seen:
                raise NonceReuseError(f"Duplicate GCM nonce detected for key_id={key_id!r}.")
            if len(queue) >= self._max_per_key:
                evicted = queue.popleft()
                seen.discard(evicted)
            seen.add(nonce)
            queue.append(nonce)


class AESGCMCipher:
    """AES-256-GCM encryptor/decryptor with strict nonce uniqueness and key rotation."""

    def __init__(self, keyring: KeyRing, *, nonce_source=os.urandom) -> None:
        self._keyring = keyring
        self._nonce_source = nonce_source
        self._nonce_tracker = _NonceTracker()
        self._aead_cache: dict[str, AESGCM] = {
            kid: AESGCM(key) for kid, key in keyring.keys.items()
        }

    @classmethod
    def from_env(cls) -> AESGCMCipher:
        return cls(KeyRing.from_env())

    @property
    def active_key_id(self) -> str:
        return self._keyring.active_key_id

    @property
    def available_key_ids(self) -> tuple[str, ...]:
        return self._keyring.key_ids

    @staticmethod
    def _build_aad(key_id: str, associated_data: bytes | None) -> bytes:
        header = f"{ENVELOPE_PREFIX}:{key_id}".encode("utf-8")
        if associated_data is None:
            return header
        return header + b"|" + associated_data

    def _generate_unique_nonce(self, key_id: str) -> bytes:
        nonce = self._nonce_source(GCM_NONCE_BYTES)
        if not isinstance(nonce, (bytes, bytearray)) or len(nonce) != GCM_NONCE_BYTES:
            raise NonceReuseError(f"Nonce generator must return exactly {GCM_NONCE_BYTES} bytes.")
        nonce_b = bytes(nonce)
        self._nonce_tracker.record_or_raise(key_id, nonce_b)
        return nonce_b

    def encrypt(self, plaintext: bytes | str, *, associated_data: bytes | None = None) -> str:
        """Encrypt bytes or UTF-8 string using active AES-256-GCM key and fresh 96-bit nonce."""
        raw_pt = plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext
        key_id = self._keyring.active_key_id
        nonce = self._generate_unique_nonce(key_id)
        aad = self._build_aad(key_id, associated_data)
        ct_and_tag = self._aead_cache[key_id].encrypt(nonce, raw_pt, aad)
        return f"{ENVELOPE_PREFIX}:{key_id}:{_b64url_encode(nonce)}:{_b64url_encode(ct_and_tag)}"

    def parse_envelope(self, token: str) -> tuple[str, bytes, bytes]:
        """Parse and validate envelope structure without leaking sensitive material."""
        if not isinstance(token, str):
            raise DecryptionError("Encrypted token must be a string.")
        parts = token.split(":")
        if len(parts) != 5 or f"{parts[0]}:{parts[1]}" != ENVELOPE_PREFIX:
            raise DecryptionError("Malformed encryption envelope header.")
        key_id, nonce_b64, ct_b64 = parts[2], parts[3], parts[4]
        if not key_id or key_id not in self._aead_cache:
            raise DecryptionError(f"Unknown or retired encryption key id: {key_id!r}.")
        nonce = _b64url_decode(nonce_b64)
        if len(nonce) != GCM_NONCE_BYTES:
            raise DecryptionError(
                f"Invalid GCM nonce length: expected {GCM_NONCE_BYTES} bytes, got {len(nonce)}."
            )
        ct_and_tag = _b64url_decode(ct_b64)
        if len(ct_and_tag) < 16:
            raise DecryptionError("Ciphertext is shorter than the 128-bit GCM authentication tag.")
        return key_id, nonce, ct_and_tag

    def decrypt(self, token: str, *, associated_data: bytes | None = None) -> bytes:
        """Verify GCM tag and decrypt envelope using matching active or legacy key."""
        key_id, nonce, ct_and_tag = self.parse_envelope(token)
        aad = self._build_aad(key_id, associated_data)
        try:
            return self._aead_cache[key_id].decrypt(nonce, ct_and_tag, aad)
        except InvalidTag as exc:
            raise DecryptionError("Authentication tag verification failed.") from exc

    def decrypt_str(self, token: str, *, associated_data: bytes | None = None) -> str:
        """Decrypt envelope and decode plaintext as UTF-8."""
        return self.decrypt(token, associated_data=associated_data).decode("utf-8")

    def encrypt_json(self, payload: Any, *, associated_data: bytes | None = None) -> str:
        """Serialize JSON payload and encrypt with AES-256-GCM."""
        serialized = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        return self.encrypt(serialized, associated_data=associated_data)

    def decrypt_json(self, token: str, *, associated_data: bytes | None = None) -> Any:
        """Decrypt AES-256-GCM envelope and parse JSON payload."""
        return json.loads(self.decrypt_str(token, associated_data=associated_data))

    def needs_rotation(self, token: str) -> bool:
        """Return True if token was encrypted with a legacy key instead of the active key."""
        key_id, _, _ = self.parse_envelope(token)
        return key_id != self._keyring.active_key_id

    def rotate(self, token: str, *, associated_data: bytes | None = None) -> str:
        """Re-encrypt ciphertext under the active key with a brand-new 96-bit nonce."""
        plaintext = self.decrypt(token, associated_data=associated_data)
        return self.encrypt(plaintext, associated_data=associated_data)
