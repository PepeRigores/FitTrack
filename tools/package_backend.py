"""Create a deterministic backend archive from an explicit source allowlist."""
import ast
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

base = Path(__file__).resolve().parents[1] / 'backend'
files = [base / name for name in ('manage.py', 'requirements.txt')]
for folder in ('api', 'api/migrations', 'fitness_tracker'):
    files.extend(p for p in (base / folder).glob('*.py') if not p.name.startswith('test') and p.name != 'asgi.py')
entries = {p.relative_to(base).as_posix(): p for p in files}
entries['rehearse.py'] = Path(__file__).with_name('rehearse.py')
out = Path(sys.argv[1])
with ZipFile(out, 'x') as archive:
    for name, source in sorted(entries.items()):
        assert not source.is_symlink()
        data = source.read_bytes()
        if name.endswith('.py'):
            ast.parse(data, feature_version=(3, 10))
        archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)
with ZipFile(out) as archive:
    assert archive.testzip() is None
    assert set(archive.namelist()) == set(entries)
print(out.name, len(entries), out.stat().st_size, sha256(out.read_bytes()).hexdigest())
