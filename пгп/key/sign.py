"""Detached ASCII-armored signature, equivalent to `gpg -ab FILE`.

Usage: key/.venv/bin/python key/sign.py path/to/file [more files...]
"""
from pathlib import Path
import sys
import warnings

from pgpy import PGPKey, PGPSignature

warnings.filterwarnings("ignore")

KEY_DIR = Path(__file__).resolve().parent
PRIVATE_KEY = KEY_DIR / "karmishen-egor-private.asc"
PUBLIC_KEY = KEY_DIR / "karmishen-egor-public.asc"
PASSWORD_FILE = KEY_DIR / "karmishen-egor-password.txt"

if len(sys.argv) < 2:
    raise SystemExit(__doc__)

key, _ = PGPKey.from_file(str(PRIVATE_KEY))
pub, _ = PGPKey.from_file(str(PUBLIC_KEY))
password = PASSWORD_FILE.read_text(encoding="ascii").strip()
print(f"Key id: {key.fingerprint.keyid}  UID: {key.userids[0]}")

for name in sys.argv[1:]:
    path = Path(name)
    data = path.read_bytes()
    with key.unlock(password):
        sig = key.sign(data)

    sig_path = path.with_name(path.name + ".asc")
    sig_path.write_text(str(sig) + "\n", encoding="ascii")

    check = PGPSignature.from_file(str(sig_path))
    ok = bool(pub.verify(data, check))
    print(f"{sig_path}: {'Good signature' if ok else 'BAD SIGNATURE'}")
