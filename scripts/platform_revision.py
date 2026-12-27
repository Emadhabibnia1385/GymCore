"""Write a new revision of the platform's own tables: python scripts/platform_revision.py "words".

It compares app/platform/models.py with an empty throwaway SQLite database brought to the newest
revision, so nothing real is read or changed. Look the file over before committing it, and
write the schema in as p002 does: `schema="platform"`, and `_schema()` for a changed table.
"""

import os
import sys
import tempfile
from pathlib import Path

folder = tempfile.mkdtemp(prefix="gymcore-platform-")
os.environ["DATABASE_URL"] = f"sqlite:///{folder}/gymcore.db"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alembic import command  # noqa: E402

from app.platform.provision import _config, migrate_platform  # noqa: E402

config = _config("migrations_platform")
versions = Path(config.get_main_option("script_location")) / "versions"
if any(versions.glob("*.py")):
    migrate_platform()
command.revision(
    config, sys.argv[1], autogenerate=True, rev_id=f"p{len(list(versions.glob('*.py'))) + 1:03}"
)
