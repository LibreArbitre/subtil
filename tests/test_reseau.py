"""Interface ouverte au réseau local : qui entre, et les chemins des autres PC traduits pour la machine de Subtil."""

import base64
from pathlib import Path

import pytest

from subtil.ui.access import PASSWORD_ENV, PathMap, from_local_network, smb_mounts
from subtil.ui.server import create_app


def test_only_the_local_network_gets_in():
    for address in ["127.0.0.1", "192.168.1.20", "10.0.0.5", "172.16.3.4", "100.101.102.103", "fe80::1",
                    "fd12:3456::1", "::1", "::ffff:192.168.1.20"]:
        assert from_local_network(address), address
    for address in ["8.8.8.8", "2a01:4f8::1", "::ffff:8.8.8.8", "", None, "pas une adresse"]:
        assert not from_local_network(address), address


def test_paths_copied_on_another_pc_are_translated():
    paths = PathMap({"\\\\nas\\films": "/mnt/films", "\\\\nas\\films\\series": "/srv/series", "Z:\\": "/mnt/z"},
                    mounts={})
    assert paths.to_local("\\\\NAS\\Films\\Un film (1999)\\Film.mkv") == str(Path("/mnt/films/Un film (1999)/Film.mkv"))
    assert paths.to_local('"\\\\nas\\films\\series\\S01"') == str(Path("/srv/series/S01"))
    assert paths.to_local("//nas/films") == "/mnt/films"
    assert paths.to_local("Z:\\Film.mkv") == str(Path("/mnt/z/Film.mkv"))
    assert paths.to_local("\\\\nas\\filmsvo\\Film.mkv") == "\\\\nas\\filmsvo\\Film.mkv"  # autre partage
    assert paths.to_local("/mnt/films/Film.mkv") == "/mnt/films/Film.mkv"


def test_shares_mounted_on_linux_are_recognized(tmp_path):
    mounts = tmp_path / "mounts"
    mounts.write_text("/dev/sda1 / ext4 rw 0 0\n"
                      "//192.168.1.10/mes\\040films /mnt/mes\\040films cifs rw,vers=3.1.1 0 0\n"
                      "nas:/export /mnt/nfs nfs4 rw 0 0\n", encoding="utf-8")
    found = smb_mounts(mounts)
    assert found == {"//192.168.1.10/mes films": "/mnt/mes films"}
    paths = PathMap({}, mounts=found)
    assert paths.to_local("\\\\192.168.1.10\\Mes films\\Film.mkv") == str(Path("/mnt/mes films/Film.mkv"))


@pytest.fixture
def config(tmp_path):
    films = tmp_path / "films"
    films.mkdir()
    (films / "Film.mkv").write_bytes(b"")
    path = tmp_path / "subtil.toml"
    path.write_text(f"[paths]\nwork_dir = '{(tmp_path / 'travail').as_posix()}'\n"
                    f"[interface.paths]\n'\\\\nas\\films' = '{films.as_posix()}'\n", encoding="utf-8")
    return path


def auth(password):
    return {"Authorization": "Basic " + base64.b64encode(f"x:{password}".encode()).decode()}


def test_local_mode_answers_only_this_machine(config):
    client = create_app(config).test_client()
    assert client.get("/api/jobs").status_code == 200
    # Un site piégé qui ferait pointer son nom vers 127.0.0.1 n'arrive pas avec le bon nom d'hôte.
    assert client.get("/api/jobs", headers={"Host": "piege.example:8765"}).status_code == 403


def test_network_mode_needs_the_password_and_the_local_network(config, monkeypatch):
    monkeypatch.setenv(PASSWORD_ENV, "un mot de passe")
    monkeypatch.setattr("subtil.ui.server.time.sleep", lambda s: None)
    client = create_app(config, network=True).test_client()
    lan = {"REMOTE_ADDR": "192.168.1.20"}
    assert client.get("/", environ_base=lan).status_code == 401
    assert client.get("/api/jobs", environ_base=lan, headers=auth("faux")).status_code == 401
    assert client.get("/api/jobs", environ_base=lan, headers=auth("un mot de passe")).status_code == 200
    public = {"REMOTE_ADDR": "8.8.8.8"}
    assert client.get("/api/jobs", environ_base=public, headers=auth("un mot de passe")).status_code == 403


def test_network_mode_without_password_lets_nobody_in(config, monkeypatch):
    monkeypatch.delenv(PASSWORD_ENV, raising=False)
    client = create_app(config, network=True).test_client()
    assert client.get("/api/jobs", environ_base={"REMOTE_ADDR": "127.0.0.1"}, headers=auth("")).status_code == 401


def test_a_path_pasted_from_another_pc_opens_the_film(config):
    client = create_app(config).test_client()
    films = (config.parent / "films").as_posix()
    data = client.get("/api/browse?path=" + "\\\\nas\\films\\Film.mkv").get_json()
    assert data["single"] and data["videos"][0]["name"] == "Film.mkv"
    roots = client.get("/api/browse?path=").get_json()["dirs"]
    assert roots[0] == films
