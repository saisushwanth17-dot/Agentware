from pathlib import Path
import sys

import streamlit as st

# Ensure repository root is importable when invoked via `streamlit run src/app.py`.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.services.sandbox import sandbox_service
from src.ui import render_mock_client_ui


def main() -> None:
    st.set_page_config(
        page_title="Agentware — Simulated Workspace",
        page_icon="📬",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    render_mock_client_ui(sandbox_service)


if __name__ == "__main__":
    main()
