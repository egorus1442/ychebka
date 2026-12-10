from pathlib import Path
import os
import secrets

from pgpy import PGPKey, PGPUID
from pgpy.constants import (
    CompressionAlgorithm,
    HashAlgorithm,
    KeyFlags,
    PubKeyAlgorithm,
    SymmetricKeyAlgorithm,
)


NAME = "Karmishen Egor"
EMAIL = "karmishen@inbox.ru"
PUBLIC_KEY = Path("karmishen-egor-public.asc")
PRIVATE_KEY = Path("karmishen-egor-private.asc")
PASSWORD_FILE = Path("karmishen-egor-password.txt")


for path in (PUBLIC_KEY, PRIVATE_KEY, PASSWORD_FILE):
    if path.exists():
        raise SystemExit(f"Refusing to overwrite existing file: {path}")

key = PGPKey.new(PubKeyAlgorithm.RSAEncryptOrSign, 3072)
uid = PGPUID.new(NAME, email=EMAIL)
key.add_uid(
    uid,
    usage={KeyFlags.Certify, KeyFlags.Sign},
    hashes=[HashAlgorithm.SHA256],
    ciphers=[SymmetricKeyAlgorithm.AES256],
    compression=[CompressionAlgorithm.ZLIB, CompressionAlgorithm.Uncompressed],
)

password = secrets.token_urlsafe(32)
key.protect(password, SymmetricKeyAlgorithm.AES256, HashAlgorithm.SHA256)

PUBLIC_KEY.write_text(str(key.pubkey), encoding="ascii")
PRIVATE_KEY.write_text(str(key), encoding="ascii")
PASSWORD_FILE.write_text(password + "\n", encoding="ascii")

os.chmod(PRIVATE_KEY, 0o600)
os.chmod(PASSWORD_FILE, 0o600)

print(f"Fingerprint: {key.fingerprint}")
print(f"Public key: {PUBLIC_KEY}")
