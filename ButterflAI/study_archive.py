"""Reuse the verified numerical runtimes already shipped in this desktop repository."""
from pathlib import Path
import io, zipfile, hashlib, json, os

def add_studies(output):
    app = Path(__file__).resolve().parent
    source = Path(os.environ.get('BUTTERFLAI_STUDY_ARCHIVE', app.parent / 'ButterflAI-Setup.exe'))
    expected = json.loads((app / 'study-runtime.json').read_text())
    data = source.read_bytes()
    # The .NET setup embeds a single unencrypted ZIP resource with no ZIP comment.
    end = data.rfind(b'PK\x05\x06')
    if end < 0:
        raise ValueError('Cannot locate the embedded study package')
    with zipfile.ZipFile(io.BytesIO(data[:end+22])) as packaged:
        for name, digest in expected.items():
            if not name.startswith(('ButterflAI/femlibs/', 'ButterflAI/wavepy/')) or '..' in name or '\\' in name:
                raise ValueError('Unexpected study runtime path')
            blob = packaged.read(name)
            if hashlib.sha256(blob).hexdigest() != digest:
                raise ValueError('Study package mismatch: '+name)
            output.writestr(name, blob)
