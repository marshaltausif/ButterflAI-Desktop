"""Stage the canonical AI files for the desktop's flat Python runtime."""
import hashlib
import json
from pathlib import Path
import shutil

def sync():
    app = Path(__file__).resolve().parent
    source = app.parent / 'AI'
    files = sorted([*source.glob('*.py'), *source.glob('*.js')])
    if not {'design_service.py', 'connections.js', 'requirements_ai.py'} <= {p.name for p in files}:
        raise RuntimeError('Check out the full repository, including AI/.')
    stamp = app / '.ai-staged.json'
    previous = json.loads(stamp.read_text()) if stamp.exists() else {}
    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    for p in files:
        dest = app / p.name
        if dest.exists() and digest(dest) not in (previous.get(p.name), digest(p)):
            raise RuntimeError(f'Local edits detected in {dest}. Move them to AI/{p.name} first.')
    for p in files:
        shutil.copyfile(p, app / p.name)
    stamp.write_text(json.dumps({p.name: digest(p) for p in files}, indent=2))

if __name__ == '__main__':
    sync()
