"""PRO-17: what the two MQTT clients actually send when they connect.

No broker and no network. The constructor is replaced with one that records its
arguments and raises a `BaseException`, which escapes both handlers in the
reconnect loops (CancelledError re-raises, and `except Exception` does not catch
a BaseException), so each loop stops after exactly one construction.
"""

import asyncio

import pytest

from app import mqtt as mqtt_module


class _Captured(BaseException):
    """Stops the infinite reconnect loop at the first client construction."""


class _FakeClient:
    calls: list[dict] = []

    def __init__(self, *args, **kwargs):
        _FakeClient.calls.append({"args": args, "kwargs": kwargs})
        raise _Captured


@pytest.fixture
def client_calls(monkeypatch):
    _FakeClient.calls = []
    monkeypatch.setattr(mqtt_module.aiomqtt, "Client", _FakeClient)
    return _FakeClient.calls


def _construct_once(loop):
    with pytest.raises(_Captured):
        asyncio.run(loop)


def test_frames_client_is_anonymous_by_default(client_calls, monkeypatch):
    monkeypatch.setattr(mqtt_module.settings, "mqtt_username", None)
    monkeypatch.setattr(mqtt_module.settings, "mqtt_password", None)

    _construct_once(mqtt_module.mqtt_ingest_loop())

    kwargs = client_calls[0]["kwargs"]
    assert kwargs["username"] is None
    assert kwargs["password"] is None


def test_events_client_is_anonymous_by_default(client_calls, monkeypatch):
    monkeypatch.setattr(mqtt_module.settings, "mqtt_username", None)
    monkeypatch.setattr(mqtt_module.settings, "mqtt_password", None)

    _construct_once(mqtt_module.events_ingest_loop())

    kwargs = client_calls[0]["kwargs"]
    assert kwargs["username"] is None
    assert kwargs["password"] is None


def test_frames_client_passes_credentials(client_calls, monkeypatch):
    monkeypatch.setattr(mqtt_module.settings, "mqtt_username", "backend")
    monkeypatch.setattr(mqtt_module.settings, "mqtt_password", "s3cret")

    _construct_once(mqtt_module.mqtt_ingest_loop())

    kwargs = client_calls[0]["kwargs"]
    assert kwargs["username"] == "backend"
    assert kwargs["password"] == "s3cret"


def test_blank_credentials_mean_anonymous(client_calls, monkeypatch):
    # An empty .env line ("MQTT_USERNAME=") gives "", not None. paho would send
    # an empty username, and the pilot broker would refuse it as anonymous.
    monkeypatch.setattr(mqtt_module.settings, "mqtt_username", "")
    monkeypatch.setattr(mqtt_module.settings, "mqtt_password", "")

    _construct_once(mqtt_module.mqtt_ingest_loop())

    kwargs = client_calls[0]["kwargs"]
    assert kwargs["username"] is None
    assert kwargs["password"] is None


def test_events_client_uses_a_persistent_session(client_calls, monkeypatch):
    # The broker's `persistence true` buys nothing if the subscriber's session
    # is cleaned up on disconnect: the queued QoS 1 event dies with it, so
    # acceptance (c) -- survive a broker restart -- would be untestable.
    _construct_once(mqtt_module.events_ingest_loop())

    kwargs = client_calls[0]["kwargs"]
    assert kwargs["clean_session"] is False
    assert kwargs["identifier"] == "prodos-backend-events"
