import httpx

from backend import routing


def test_model_boundary(monkeypatch, client, account):
    h = account()
    monkeypatch.setenv("SHIFT_LLM_URL", "http://127.0.0.1:9911/v1/chat/completions")
    calls = []

    def respond(url, **kw):
        calls.append(kw["json"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": '{"tool":"income"}'}}]},
        )

    monkeypatch.setattr(routing.httpx, "post", respond)

    def ask(text, use=True):
        return client.post(
            "/api/ask",
            headers=h,
            json={"text": text, "language": "English", "use_model": use},
        ).json()

    assert ask("How did I do? ", False)["tool"] == "clarify"
    assert ask("transfer funds")["tool"] == "clarify" and not calls
    a = ask("How did I do?")
    assert a["engine"] == "model" and "4100" in a["reply"]
    assert "Ravi" not in str(calls) and "4500" not in str(calls)

    def malformed(url, **kw):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": '{"tool":"delete"}'}}]},
        )

    monkeypatch.setattr(routing.httpx, "post", malformed)
    assert ask("budget")["engine"] == "fallback"

    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("busy")

    monkeypatch.setattr(routing.httpx, "post", timeout)
    assert ask("net earnings")["tool"] == "income"
