"""Chatbot evals run only when asked, and only on a free model (D-112).

They call a real model, so the normal suite never collects them. Run them with

    CHATBOT_EVAL=1 OPENROUTER_API_KEY=... uv run pytest tests/evals -n 0 --no-cov -s

`CHATBOT_EVAL_MODEL` picks the model; it must be an OpenRouter `:free` model, and
anything else stops the run before a single request goes out.
"""

import os

import pytest

DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl:free"

if os.environ.get("CHATBOT_EVAL") != "1":
    collect_ignore_glob = ["test_*.py"]


@pytest.fixture(scope="session")
def eval_model() -> str:
    model = os.environ.get("CHATBOT_EVAL_MODEL", DEFAULT_MODEL).strip()
    if not model.endswith(":free"):
        pytest.exit(f"Evals run only on a free model; {model!r} is not one.", returncode=2)
    if not os.environ.get("OPENROUTER_API_KEY"):
        pytest.exit("Set OPENROUTER_API_KEY to run the chatbot evals.", returncode=2)
    return model
