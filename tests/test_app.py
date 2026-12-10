from datetime import datetime

METING = {
    "hostname": "test-vm", "os": "Rocky Linux 9", "tijd": "",
    "avg_cpu_perc": 42.5, "cpu_kernen": 2, "load_1m": 0.3,
    "mem_perc": 61.0, "swap_perc": 0, "disk_perc": 40, "free_diskspace": 20.1,
    "net_in_kbs": 3.2, "net_uit_kbs": 1.1, "uptime_uur": 5, "processen": 140,
    "gebruikers": 1, "top_proces": "python3", "top_proces_cpu": 4.0,
}


def meting(**extra):
    m = dict(METING, tijd=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    m.update(extra)
    return m


def test_geldige_meting_wordt_opgeslagen(client):
    r = client.post("/management.py", json=meting())
    assert r.status_code == 200
    data = client.get("/api/metingen").get_json()
    assert data[0]["hostname"] == "test-vm"
    assert data[0]["cpu_perc"] == 42.5


def test_meting_zonder_verplicht_veld_wordt_geweigerd(client):
    m = meting()
    del m["mem_perc"]
    r = client.post("/management.py", json=m)
    assert r.status_code == 400
    assert b"mem_perc" in r.data


def test_meting_met_tekst_in_plaats_van_getal_wordt_geweigerd(client):
    r = client.post("/management.py", json=meting(avg_cpu_perc="veel"))
    assert r.status_code == 400


def test_lege_meting_wordt_geweigerd(client):
    assert client.post("/management.py", json={}).status_code == 400


def test_paginas_werken(client):
    client.post("/management.py", json=meting())
    for url in ["/", "/agents", "/grafieken", "/systeem/test-vm"]:
        r = client.get(url)
        assert r.status_code == 200, url
        assert b"test-vm" in r.data, url


def test_grafiek_is_een_png(client):
    for i in range(3):
        client.post("/management.py", json=meting(avg_cpu_perc=10 * i))
    for url in ["/grafiek/test-vm.png", "/grafiek/alle/cpu_perc.png", "/grafiek/alle/mem_perc.png"]:
        r = client.get(url)
        assert r.status_code == 200, url
        assert r.mimetype == "image/png"
        assert r.data[:8] == b"\x89PNG\r\n\x1a\n"


def test_onbekend_systeem_geeft_404(client):
    assert client.get("/systeem/bestaat-niet").status_code == 404
    assert client.get("/grafiek/bestaat-niet.png").status_code == 404
    assert client.get("/grafiek/alle/hack.png").status_code == 404
