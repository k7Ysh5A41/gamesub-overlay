"""Regenerate file hashes after a local rebuild in a trusted source tree."""
import json,hashlib
from pathlib import Path
base=Path(__file__).resolve().parents[1]
listed=json.loads((base/'manifest.json').read_text())
for n in listed:
    with (base/n).open('rb') as f:listed[n]=hashlib.file_digest(f,'sha256').hexdigest()
(base/'manifest.json').write_text(json.dumps(listed,indent=1,ensure_ascii=False))
