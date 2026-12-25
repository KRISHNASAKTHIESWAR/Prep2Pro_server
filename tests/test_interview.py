"""Run with: python -m pytest tests"""
import json
import os
import sys
import types
from datetime import datetime, timedelta

import httpx
import openai
import pytest

os.environ["ALLOW_CUSTOM_LLM_URL"] = "0"
# Replace the Supabase client so tests need no network or credentials.
sys.modules["app.supabase_client"] = types.SimpleNamespace(supabase_client=None)

from app import create_app, llm  # noqa: E402
from app.extensions import socketio  # noqa: E402
from app.interview import routes  # noqa: E402
from app.interview.utils import format_problems  # noqa: E402

KEY = "sk-secret-value"
HEADERS = {"X-LLM-Provider": "openai", "X-LLM-Key": KEY, "X-LLM-Model": "some-model"}
PROBLEM = {"data": {"question": {"title": "3Sum", "difficulty": "Medium", "content": "<p>a &lt; b</p>"}}}


class FakeRedis(dict):
    def set(self, key, value, ex=None):
        assert ex, "sessions must expire"
        self[key] = value

    def delete(self, key):
        self.pop(key, None)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(routes, "redis_client", FakeRedis())
    monkeypatch.setattr(llm, "stream", lambda config, prompt: iter(["How ", "so?"]))
    return create_app()


def start(session_id="a" * 32, **extra):
    routes.save_session(session_id, {
        "rules": {"rule_content": "RULES"}, "resume": "", "chat_history": [],
        "start_time": datetime.now().isoformat(), **extra})
    return session_id


@pytest.mark.parametrize("problems", [PROBLEM, [PROBLEM, PROBLEM], [None, PROBLEM], None])
def test_next_question_accepts_every_problem_shape(app, problems):
    response = app.test_client().post(
        "/interview/next_question", headers=HEADERS,
        data={"session_id": start(problems=problems), "user_answer": "hi"})
    assert response.status_code == 200
    assert response.json == {"question": "How so?"}


def test_format_problems_strips_html():
    assert format_problems(PROBLEM) == "3Sum (Medium)\na < b"


def test_questions_reach_only_the_asking_socket(app):
    asker, other = socketio.test_client(app), socketio.test_client(app)
    sid = socketio.server.manager.sid_from_eio_sid(asker.eio_sid, "/")
    app.test_client().post("/interview/next_question", headers=HEADERS,
                           data={"session_id": start(), "user_answer": "hi", "socket_id": sid})
    assert [m["args"][0]["chunk"] for m in asker.get_received()] == ["How ", "so?"]
    assert other.get_received() == []


@pytest.mark.parametrize("session_id", ["SDE_HR_resume", "*", "../x", "b" * 32])
def test_unknown_sessions_are_rejected(app, session_id):
    response = app.test_client().post("/interview/next_question", headers=HEADERS,
                                      data={"session_id": session_id, "user_answer": "hi"})
    assert response.status_code == 404


def test_key_is_never_stored(app):
    app.test_client().post("/interview/next_question", headers=HEADERS,
                           data={"session_id": start(), "user_answer": "hi"})
    assert KEY not in json.dumps(routes.redis_client)
    assert KEY not in repr(llm.LLMConfig("https://x", "m", KEY))


def test_missing_key_and_custom_urls_are_refused(app):
    client = app.test_client()
    assert client.post("/llm/test").status_code == 400
    custom = {**HEADERS, "X-LLM-Provider": "custom", "X-LLM-Base-URL": "http://169.254.169.254/"}
    assert client.post("/llm/test", headers=custom).status_code == 403


def test_only_known_origins_get_cors(app):
    client = app.test_client()
    ok = client.get("/user/profile", headers={"Origin": "http://localhost:8080"})
    bad = client.get("/user/profile", headers={"Origin": "https://evil.example"})
    assert ok.headers["Access-Control-Allow-Origin"] == "http://localhost:8080"
    assert "Access-Control-Allow-Origin" not in bad.headers


@pytest.mark.parametrize("status, body, expected", [
    (401, None, 401),
    (400, [{"error": {"message": "Please pass a valid API key"}}], 401),  # Gemini
    (400, "Incorrect API key provided.", 401),  # xAI
    (429, None, 429),
    (500, None, 502),
])
def test_provider_errors_are_safe_to_show(status, body, expected):
    response = httpx.Response(status, request=httpx.Request("POST", "https://x"))
    error = llm._friendly(openai.APIStatusError(f"echoes {KEY}", response=response, body=body))
    assert error.status == expected
    assert KEY not in error.message


def answer(app, session_id):
    return app.test_client().post("/interview/next_question", headers=HEADERS,
                                  data={"session_id": session_id, "user_answer": "latest answer"})


def test_the_word_conclude_does_not_end_the_interview(app, monkeypatch):
    question = "What did you conclude from that test?"
    monkeypatch.setattr(llm, "stream", lambda config, prompt: iter([question]))
    response = answer(app, start())
    assert (response.status_code, response.json) == (200, {"question": question})


def test_interview_ends_on_time_and_keeps_the_last_answer(app):
    started = datetime.now() - timedelta(minutes=routes.INTERVIEW_MINUTES)
    sid = start(start_time=started.isoformat())
    assert answer(app, sid).status_code == 408
    assert routes.load_session(sid)["chat_history"][-1]["content"] == "latest answer"


def test_interviewer_sees_everything(app, monkeypatch):
    prompts = []
    monkeypatch.setattr(llm, "stream", lambda config, prompt: prompts.append(prompt) or iter(["Next?"]))
    history = [{"role": "user", "content": f"answer {i}"} for i in range(10)]
    answer(app, start(resume="x" * 3000 + "RESUME-END", position="Data Lead", chat_history=history))
    for expected in ["RULES", "RESUME-END", "Data Lead", "Candidate: answer 0", "Candidate: latest answer"]:
        assert expected in prompts[0]
