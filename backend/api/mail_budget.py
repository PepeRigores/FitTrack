"""Rolling send limits shared by workers on one POSIX filesystem."""
import json
import os
import tempfile
import time
from pathlib import Path


class BudgetExceeded(Exception):
    pass


def reserve(contact):
    import fcntl

    root = Path(os.environ['FITTRACK_MAIL_DIR'])
    if not root.is_absolute() or root.stat().st_mode & 0o077:
        raise RuntimeError('Private mail quota directory required')
    category, cap = ('contact', 10) if contact else ('auth', 70)
    path = root / (category + '.json')
    with (root / 'budget.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        now = time.time()
        history = json.loads(path.read_text()) if path.exists() else []
        recent = [stamp for stamp in history if stamp > now - 86400]
        if len(recent) >= cap:
            raise BudgetExceeded()
        with tempfile.NamedTemporaryFile(mode='w', dir=root, delete=False) as tmp:
            json.dump(recent + [now], tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
