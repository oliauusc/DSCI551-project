"""Configuration and missing-secrets behavior (no live services needed)."""
import pytest

from src import config, mysql_db


def test_mysql_config_incomplete_without_secrets():
    cfg = config.mysql_config()
    assert cfg.host == "127.0.0.1"
    assert cfg.database == "college_scorecard"
    assert not cfg.is_complete  # no user -> unusable


def test_mysql_config_reads_env(monkeypatch):
    monkeypatch.setenv("MYSQL_USER", "scorecard")
    monkeypatch.setenv("MYSQL_PASSWORD", "s3cret")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    cfg = config.mysql_config()
    assert cfg.is_complete
    assert cfg.user == "scorecard"
    assert cfg.port == 3307


def test_mysql_config_bad_port_falls_back(monkeypatch):
    monkeypatch.setenv("MYSQL_PORT", "not-a-number")
    assert config.mysql_config().port == 3306


def test_get_engine_raises_friendly_error_when_unconfigured():
    mysql_db.reset_engine()
    with pytest.raises(mysql_db.MySQLNotConfigured, match="secrets.toml"):
        mysql_db.get_engine()
    mysql_db.reset_engine()


def test_normalize_private_key_expands_escaped_newlines():
    raw = "-----BEGIN PRIVATE KEY-----\\nABC\\n-----END PRIVATE KEY-----\\n"
    normalized = config.normalize_private_key(raw)
    assert "\\\\n" not in normalized
    assert normalized.count("\n") == 3


def test_firebase_credentials_none_when_unconfigured():
    assert config.firebase_credentials() == (None, None)


def test_firebase_credentials_inline_dict_normalized(monkeypatch):
    monkeypatch.setattr(
        config,
        "_inline_service_account",
        lambda: {"project_id": "demo", "private_key": "-----\\nBODY\\nEND-----\\n"},
    )
    mode, payload = config.firebase_credentials()
    assert mode == "dict"
    assert payload["private_key"].count("\n") == 3


def test_firebase_credentials_file_path(monkeypatch):
    monkeypatch.setattr(config, "_inline_service_account", lambda: None)
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT", "secrets/sa.json")
    mode, payload = config.firebase_credentials()
    assert mode == "file"
    assert payload.name == "sa.json"
    assert payload.is_absolute() is False or str(payload).startswith("/")


def test_firebase_credentials_adc(monkeypatch):
    monkeypatch.setattr(config, "_inline_service_account", lambda: None)
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/tmp/adc.json")
    assert config.firebase_credentials() == ("adc", None)
