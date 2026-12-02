"""Start EduTrack CRM. In VS Code, open this file and press the Run button."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PYTHON = [ROOT / ".venv" / "bin" / "python", ROOT / ".venv" / "Scripts" / "python.exe"]

if __name__ == "__main__":
    # use the project's own environment, whichever interpreter VS Code picked
    python = next((str(p) for p in VENV_PYTHON if p.exists()), sys.executable)
    try:
        sys.exit(subprocess.call([python, "-m", "streamlit", "run", "app.py",
                                  "--server.port", "8501"], cwd=ROOT))
    except KeyboardInterrupt:
        pass
