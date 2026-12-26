import pytest

from crop_engine.auth_ui import auth_mode, oidc_is_configured


class FakeStreamlit:
    def __init__(self, secrets):
        self.secrets = secrets


def test_authentication_bypass_requires_explicit_development_mode(monkeypatch) -> None:
    monkeypatch.setenv("CROP_AUTH_MODE", "disabled")
    monkeypatch.setenv("CROP_ENV", "development")
    assert auth_mode() == "disabled"

    monkeypatch.setenv("CROP_ENV", "production")
    with pytest.raises(RuntimeError, match="only in development or test"):
        auth_mode()


def test_oidc_configuration_requires_all_shared_and_provider_fields() -> None:
    config = {
        "auth": {
            "redirect_uri": "https://crop.example.test/oauth2callback",
            "cookie_secret": "a-long-random-cookie-secret",
            "client_id": "client-id",
            "client_secret": "client-secret",
            "server_metadata_url": "https://identity.example.test/.well-known/openid-configuration",
        }
    }
    assert oidc_is_configured(FakeStreamlit(config))
    del config["auth"]["client_secret"]
    assert not oidc_is_configured(FakeStreamlit(config))


def test_oidc_configuration_fails_closed_when_secrets_are_missing() -> None:
    assert not oidc_is_configured(FakeStreamlit({}))
