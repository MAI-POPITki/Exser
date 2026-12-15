import httpx

from app.core.config import get_settings


def test_guest_help(client, monkeypatch):
    url = "/api/v1/ai/help"
    payload = {"question": "А где его найти?", "history": [{"role": "user", "text": "SmartDay"}]}
    assert client.post(url, json=payload).json()["provider"] == "local"
    monkeypatch.setattr(get_settings(), "AI_API_KEY", "test")

    def send(path, **kwargs):
        assert kwargs["messages"][-2]["content"] == "SmartDay"
        return {"choices": [{"message": {"content": "В меню"}}]}

    monkeypatch.setattr("app.modules.ai.assistant.post", send)
    assert client.post(url, json=payload).json()["answer"] == "В меню"

    def fail(*args, **kwargs):
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr("app.modules.ai.assistant.post", fail)
    assert client.post(url, json=payload).json()["answer"] is None
    payload["history"][0]["role"] = "system"
    assert client.post(url, json=payload).status_code == 422
