"""Case-sensitive, structured symbol identities; no lossy name normalization."""
import json
from hashlib import sha256

def symbol_id(language, kind, *identity):
    payload = json.dumps([language, kind, *identity], ensure_ascii=True, separators=(",", ":"))
    return f"{language}:{kind}:{sha256(payload.encode()).hexdigest()}"
