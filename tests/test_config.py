import pytest
from app.config import Settings
from pydantic import ValidationError


def test_secret_key_is_required(monkeypatch):
    monkeypatch.delenv("TALENT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize("value", ["too-short", "dev-talenttrack-secret-change-in-prod-please"])
def test_weak_or_placeholder_secret_is_rejected(monkeypatch, value):
    monkeypatch.setenv("TALENT_SECRET_KEY", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_demo_data_is_off_by_default(monkeypatch):
    monkeypatch.setenv("TALENT_SECRET_KEY", "x" * 40)
    assert Settings(_env_file=None).seed_demo_data is False


def test_demo_password_is_read_from_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("TALENT_DEMO_PASSWORD", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("TALENT_SECRET_KEY=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\nTALENT_DEMO_PASSWORD=from-env-file\n")
    assert Settings(_env_file=env_file).demo_password == "from-env-file"
