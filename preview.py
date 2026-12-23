"""Local, disposable preview. Production WSGI continues to import app:app."""
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from portal import create_app


def preview_app(directory):
    root = Path(directory)
    return create_app({
        "DATABASE": root / "preview.db",
        "SANDBOX_DIR": root / "sandboxes",
        "ADMIN_HASH": None,
        "SECRET_KEY": secrets.token_hex(32),
        "SESSION_COOKIE_NAME": "pharma_preview",
        "SESSION_COOKIE_SECURE": False,
    })


if __name__ == "__main__":
    with TemporaryDirectory(prefix="pharmaconnect-preview-") as directory:
        preview_app(directory).run(host="127.0.0.1", port=5050, debug=False, use_reloader=False)
