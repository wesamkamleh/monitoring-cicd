import sys
from pathlib import Path

import config

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))


def test_server_config_komt_uit_yaml():
    assert config.BESTAND.name == "server.yml"
    assert config.POORT == 5000
    assert config.DB_TYPE in ("sqlite", "mariadb")
    assert set(config.GRENZEN) == {"cpu_perc", "mem_perc", "disk_perc", "swap_perc"}


def test_geen_wachtwoord_in_config_bestand():
    assert "wachtwoord" not in config.BESTAND.read_text().lower()


def test_agent_config_komt_uit_yaml(tmp_path):
    import agent
    bestand = tmp_path / "agent.yml"
    bestand.write_text("server_url: http://10.0.0.1:5000/management.py\ninterval: 10\n")
    cfg = agent.laad_config(bestand)
    assert cfg["server_url"] == "http://10.0.0.1:5000/management.py"
    assert cfg["interval"] == 10
    assert cfg["timeout"] == 5
    assert agent.SERVER_URL.startswith("http")
