from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors as genai_errors

import agent


def _rate_limit_error(retry_delay_seconds: float | None = None) -> genai_errors.ClientError:
    error_body = {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota exceeded"}
    if retry_delay_seconds is not None:
        error_body["details"] = [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": f"{retry_delay_seconds}s"}]
    return genai_errors.ClientError(429, {"error": error_body})


def _bad_request_error() -> genai_errors.ClientError:
    return genai_errors.ClientError(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "bad request"}})


def _fake_response(text: str = "", function_calls: list | None = None):
    parts = []
    if text:
        parts.append(SimpleNamespace(text=text, function_call=None))
    for fc in function_calls or []:
        parts.append(SimpleNamespace(text=None, function_call=fc))
    content = SimpleNamespace(parts=parts or None)
    candidate = SimpleNamespace(content=content)
    return SimpleNamespace(candidates=[candidate], text=text)


def _fake_function_call(name: str, args: dict | None = None):
    return SimpleNamespace(name=name, args=args or {})


class TestExtractRetryDelaySeconds:
    def test_parses_retry_info_seconds(self):
        exc = _rate_limit_error(retry_delay_seconds=18.5)

        assert agent._extract_retry_delay_seconds(exc) == 18.5

    def test_returns_none_when_no_retry_info(self):
        exc = _rate_limit_error()

        assert agent._extract_retry_delay_seconds(exc) is None

    def test_returns_none_for_malformed_details(self):
        exc = genai_errors.ClientError(429, {"error": {"code": 429, "details": [{"@type": "SomethingElse"}]}})

        assert agent._extract_retry_delay_seconds(exc) is None


class TestComputeBackoffDelay:
    def test_prefers_server_provided_delay(self):
        exc = _rate_limit_error(retry_delay_seconds=7)

        assert agent._compute_backoff_delay(attempt=0, exc=exc) == 7

    def test_falls_back_to_exponential_backoff(self):
        exc = _rate_limit_error()

        assert agent._compute_backoff_delay(attempt=0, exc=exc) == agent.BASE_BACKOFF_SECONDS
        assert agent._compute_backoff_delay(attempt=1, exc=exc) == agent.BASE_BACKOFF_SECONDS * 2
        assert agent._compute_backoff_delay(attempt=2, exc=exc) == agent.BASE_BACKOFF_SECONDS * 4


class TestGenerateContentWithRetry:
    def test_succeeds_immediately_without_retry(self):
        client = MagicMock()
        client.models.generate_content.return_value = _fake_response(text="ok")
        sleep_fn = MagicMock()

        result = agent._generate_content_with_retry(client, sleep_fn=sleep_fn, model="m", contents=[])

        assert result.text == "ok"
        sleep_fn.assert_not_called()
        assert client.models.generate_content.call_count == 1

    def test_retries_on_429_then_succeeds(self):
        client = MagicMock()
        client.models.generate_content.side_effect = [
            _rate_limit_error(retry_delay_seconds=2),
            _fake_response(text="ok after retry"),
        ]
        sleep_fn = MagicMock()

        result = agent._generate_content_with_retry(client, sleep_fn=sleep_fn, model="m", contents=[])

        assert result.text == "ok after retry"
        sleep_fn.assert_called_once_with(2)
        assert client.models.generate_content.call_count == 2

    def test_raises_after_exhausting_max_retries(self):
        client = MagicMock()
        client.models.generate_content.side_effect = [_rate_limit_error() for _ in range(agent.MAX_RATE_LIMIT_RETRIES + 1)]
        sleep_fn = MagicMock()

        with pytest.raises(genai_errors.ClientError) as exc_info:
            agent._generate_content_with_retry(client, sleep_fn=sleep_fn, model="m", contents=[])

        assert exc_info.value.code == 429
        assert client.models.generate_content.call_count == agent.MAX_RATE_LIMIT_RETRIES + 1
        assert sleep_fn.call_count == agent.MAX_RATE_LIMIT_RETRIES

    def test_non_429_client_error_is_not_retried(self):
        client = MagicMock()
        client.models.generate_content.side_effect = _bad_request_error()
        sleep_fn = MagicMock()

        with pytest.raises(genai_errors.ClientError) as exc_info:
            agent._generate_content_with_retry(client, sleep_fn=sleep_fn, model="m", contents=[])

        assert exc_info.value.code == 400
        sleep_fn.assert_not_called()
        assert client.models.generate_content.call_count == 1


class TestRunTurnRateLimitHandling:
    def _fake_client(self, side_effect):
        client = MagicMock()
        client.models.generate_content.side_effect = side_effect
        return client

    def test_recovers_from_a_transient_429_within_a_turn(self, monkeypatch):
        session_id = "retry-test-recovers"
        agent._SESSIONS.pop(session_id, None)
        client = self._fake_client([_rate_limit_error(retry_delay_seconds=0), _fake_response(text="こんにちは")])
        monkeypatch.setattr(agent, "get_client", lambda: client)
        monkeypatch.setattr(agent.time, "sleep", lambda seconds: None)

        result = agent.run_turn(session_id, "こんにちは")

        assert result["reply"] == "こんにちは"
        agent._SESSIONS.pop(session_id, None)

    def test_returns_graceful_message_and_rolls_back_history_when_retries_exhausted(self, monkeypatch):
        session_id = "retry-test-exhausted"
        agent._SESSIONS.pop(session_id, None)
        client = self._fake_client([_rate_limit_error() for _ in range(agent.MAX_RATE_LIMIT_RETRIES + 1)])
        monkeypatch.setattr(agent, "get_client", lambda: client)
        monkeypatch.setattr(agent.time, "sleep", lambda seconds: None)

        result = agent.run_turn(session_id, "予算3万円くらいでネックレスを探しています")

        assert result == {
            "reply": agent.RATE_LIMIT_REPLY,
            "tool_events": [],
            "quick_replies": None,
            "product_cards": None,
            "model_url": None,
        }
        # the failed turn must not leave a dangling, unanswered user message
        # in history - the next call should start from a clean slate.
        assert agent.get_session(session_id).history == []
        agent._SESSIONS.pop(session_id, None)

    def test_non_429_client_error_still_raises_and_rolls_back_history(self, monkeypatch):
        session_id = "retry-test-non-429"
        agent._SESSIONS.pop(session_id, None)
        client = self._fake_client([_bad_request_error()])
        monkeypatch.setattr(agent, "get_client", lambda: client)
        monkeypatch.setattr(agent.time, "sleep", lambda seconds: None)

        with pytest.raises(genai_errors.ClientError) as exc_info:
            agent.run_turn(session_id, "test")

        assert exc_info.value.code == 400
        assert agent.get_session(session_id).history == []
        agent._SESSIONS.pop(session_id, None)

    def test_session_can_proceed_normally_after_a_rate_limited_turn(self, monkeypatch):
        session_id = "retry-test-recover-next-turn"
        agent._SESSIONS.pop(session_id, None)
        client = self._fake_client(
            [
                *[_rate_limit_error() for _ in range(agent.MAX_RATE_LIMIT_RETRIES + 1)],
                _fake_response(text="次のターンは成功しました"),
            ]
        )
        monkeypatch.setattr(agent, "get_client", lambda: client)
        monkeypatch.setattr(agent.time, "sleep", lambda seconds: None)

        first = agent.run_turn(session_id, "1回目")
        second = agent.run_turn(session_id, "2回目")

        assert first["reply"] == agent.RATE_LIMIT_REPLY
        assert second["reply"] == "次のターンは成功しました"
        agent._SESSIONS.pop(session_id, None)


class TestUiSyncOnlyRoundStopsTheLoop:
    """Pins the structural fix: offer_quick_replies/present_products/
    show_3d_model exist only to sync the UI, so the model never needs to
    see their function response and generate more text. Asking for another
    round anyway was the source of the model hallucinating the rest of the
    conversation - a data tool (set_customer_context etc.) genuinely needs
    that follow-up round, so it must still get one.
    """

    def test_stops_after_a_ui_sync_only_round_once_there_is_real_text(self, monkeypatch):
        session_id = "loop-test-ui-sync-stop"
        agent._SESSIONS.pop(session_id, None)
        client = MagicMock()
        client.models.generate_content.return_value = _fake_response(
            text="こちらが本命のご提案です。",
            function_calls=[_fake_function_call("offer_quick_replies", {"options": ["ゴールド系", "シルバー系"]})],
        )
        monkeypatch.setattr(agent, "get_client", lambda: client)

        result = agent.run_turn(session_id, "テスト")

        assert client.models.generate_content.call_count == 1
        assert result["reply"] == "こちらが本命のご提案です。"
        assert result["quick_replies"] == ["ゴールド系", "シルバー系"]
        agent._SESSIONS.pop(session_id, None)

    def test_continues_the_loop_when_a_data_tool_is_also_called(self, monkeypatch):
        session_id = "loop-test-data-tool-continues"
        agent._SESSIONS.pop(session_id, None)
        client = MagicMock()
        client.models.generate_content.side_effect = [
            _fake_response(
                text="",
                function_calls=[_fake_function_call("set_customer_context", {"occasion": "gift_partner", "budget_max_jpy": 30000})],
            ),
            _fake_response(text="承知いたしました。ご提案いたします。"),
        ]
        monkeypatch.setattr(agent, "get_client", lambda: client)

        result = agent.run_turn(session_id, "テスト")

        assert client.models.generate_content.call_count == 2
        assert result["reply"] == "承知いたしました。ご提案いたします。"
        agent._SESSIONS.pop(session_id, None)

    def test_continues_the_loop_when_a_ui_sync_tool_is_called_before_any_text(self, monkeypatch):
        # if offer_quick_replies is called with nothing written yet this
        # turn, there is no reply to show the customer - must not stop.
        session_id = "loop-test-ui-sync-no-text-yet"
        agent._SESSIONS.pop(session_id, None)
        client = MagicMock()
        client.models.generate_content.side_effect = [
            _fake_response(text="", function_calls=[_fake_function_call("offer_quick_replies", {"options": ["A", "B"]})]),
            _fake_response(text="こちらが本命のご提案です。"),
        ]
        monkeypatch.setattr(agent, "get_client", lambda: client)

        result = agent.run_turn(session_id, "テスト")

        assert client.models.generate_content.call_count == 2
        assert result["reply"] == "こちらが本命のご提案です。"
        agent._SESSIONS.pop(session_id, None)

    def test_stops_after_ui_sync_only_round_even_when_multiple_ui_sync_tools_called_together(self, monkeypatch):
        session_id = "loop-test-multiple-ui-sync-tools"
        agent._SESSIONS.pop(session_id, None)
        client = MagicMock()
        client.models.generate_content.return_value = _fake_response(
            text="こちらのペンダントの3Dモデルをご覧ください。",
            function_calls=[
                _fake_function_call("show_3d_model", {"product_id": 2}),
                _fake_function_call("offer_quick_replies", {"options": ["気に入った", "他も見たい"]}),
            ],
        )
        monkeypatch.setattr(agent, "get_client", lambda: client)

        result = agent.run_turn(session_id, "テスト")

        assert client.models.generate_content.call_count == 1
        assert result["reply"] == "こちらのペンダントの3Dモデルをご覧ください。"
        agent._SESSIONS.pop(session_id, None)
