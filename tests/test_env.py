"""Le .env écrit par save_env doit être relu au démarrage suivant, où que soit le TOML."""

import os

import pytest

from subtil import config

NAME = "SUBTIL_TEST_CLE"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.setenv(NAME, "")  # pour que monkeypatch efface la variable après le test
    monkeypatch.delenv(NAME)


def restart(path=None):
    os.environ.pop(NAME, None)
    config.load(path)
    return os.environ.get(NAME)


def test_key_saved_next_to_an_explicit_config_is_read_again(tmp_path, monkeypatch):
    elsewhere = tmp_path / "autre"
    elsewhere.mkdir()
    toml = elsewhere / "subtil.toml"
    toml.write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert config.save_env(config.load(toml), NAME, "abc") == elsewhere / ".env"
    assert restart(toml) == "abc"


def test_key_saved_without_config_is_read_again(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config.save_env(config.load(), NAME, "abc")
    assert restart() == "abc"


def test_environment_variable_wins_over_env_file(tmp_path, monkeypatch):
    (tmp_path / "subtil.toml").write_text("", encoding="utf-8")
    (tmp_path / ".env").write_text(f"{NAME}=fichier\n", encoding="utf-8")
    monkeypatch.setenv(NAME, "systeme")
    config.load(tmp_path / "subtil.toml")
    assert os.environ[NAME] == "systeme"
