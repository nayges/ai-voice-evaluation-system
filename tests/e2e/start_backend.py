import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
env = os.environ.copy()
env["PYTHONPATH"] = str(ROOT)
env.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://voiceeval:voiceeval_local_dev@localhost:5433/voiceeval_e2e",
)

subprocess.run([sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"], check=True, env=env)
subprocess.run([sys.executable, "-m", "backend.app.services.seed"], check=True, env=env)
os.execvpe(
    sys.executable,
    [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8101"],
    env,
)
