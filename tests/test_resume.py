import sys
import time
import types
from concurrent.futures import ThreadPoolExecutor

sys.modules.setdefault("app.supabase_client", types.SimpleNamespace(supabase_client=None))

from app import llm  # noqa: E402
from app.resume import utils  # noqa: E402


def test_models_load_once_across_simultaneous_checks(monkeypatch):
    loads = []

    class Model:
        def __init__(self, *_, **__):
            loads.append("model")
            time.sleep(0.05)

        def encode(self, texts):
            return [[1.0, 0.0]]

    class Grammar:
        def __init__(self, *_):
            loads.append("grammar")
            time.sleep(0.05)

        def check(self, text):
            return []

    monkeypatch.setattr(utils, "SentenceTransformer", Model)
    monkeypatch.setattr(utils.language_tool_python, "LanguageTool", Grammar)
    monkeypatch.setattr(llm, "stream", lambda config, prompt: iter(["Good."]))
    utils._embedding_model.cache_clear()
    utils._grammar_tool.cache_clear()
    try:
        with ThreadPoolExecutor(5) as pool:
            results = list(pool.map(lambda _: utils.evaluate_resume("resume", "job", None), range(5)))
    finally:
        utils._embedding_model.cache_clear()
        utils._grammar_tool.cache_clear()

    assert sorted(loads) == ["grammar", "model"]
    assert {result["ats-score-breakdown"]["grammar-score"] for result in results} == {30}
