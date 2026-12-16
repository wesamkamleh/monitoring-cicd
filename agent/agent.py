import logging
import os
import platform
import socket
import time
from datetime import datetime
from pathlib import Path

import psutil
import requests
import yaml

MAP = Path(__file__).parent


def laad_config(pad=MAP / "agent.yml"):
    with open(pad, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return {"server_url": cfg["server_url"], "interval": int(cfg["interval"]),
            "timeout": int(cfg.get("timeout", 5)), "logbestand": cfg.get("logbestand", "agent.log")}


CONFIG = laad_config(os.environ.get("AGENT_CONFIG", MAP / "agent.yml"))
SERVER_URL = CONFIG["server_url"]
INTERVAL = CONFIG["interval"]
TIMEOUT = CONFIG["timeout"]

logging.basicConfig(filename=MAP / CONFIG["logbestand"], level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("agent")

vorige_net = None
vorige_tijd = None


def top_proces(kernen):
    beste = ("-", 0.0)
    for p in psutil.process_iter(["name"]):
        try:
            if p.pid == 0 or p.info["name"] in ("System Idle Process", "Idle"):
                continue
            gebruik = p.cpu_percent(None) / kernen
            if gebruik > beste[1]:
                beste = (p.info["name"] or "?", round(gebruik, 1))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return beste


def netwerk_snelheid():
    global vorige_net, vorige_tijd
    nu, tellers = time.time(), psutil.net_io_counters()
    if vorige_net is None:
        snelheid = (0.0, 0.0)
    else:
        sec = max(nu - vorige_tijd, 1)
        snelheid = (round((tellers.bytes_recv - vorige_net.bytes_recv) / 1024 / sec, 1),
                    round((tellers.bytes_sent - vorige_net.bytes_sent) / 1024 / sec, 1))
    vorige_net, vorige_tijd = tellers, nu
    return snelheid


def verzamel_metingen():
    kernen = psutil.cpu_count() or 1
    for p in psutil.process_iter():
        try:
            p.cpu_percent(None)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    cpu = psutil.cpu_percent(interval=1)
    naam, naam_cpu = top_proces(kernen)

    schijf = psutil.disk_usage("C:\\" if platform.system() == "Windows" else "/")
    net_in, net_uit = netwerk_snelheid()

    return {
        "hostname": socket.gethostname(),
        "os": f"{platform.system()} {platform.release()}",
        "tijd": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "avg_cpu_perc": cpu,
        "cpu_kernen": kernen,
        "load_1m": round(psutil.getloadavg()[0], 2),
        "mem_perc": psutil.virtual_memory().percent,
        "swap_perc": psutil.swap_memory().percent,
        "disk_perc": schijf.percent,
        "free_diskspace": round(schijf.free / 1024**3, 1),
        "net_in_kbs": net_in,
        "net_uit_kbs": net_uit,
        "uptime_uur": round((time.time() - psutil.boot_time()) / 3600, 1),
        "processen": len(psutil.pids()),
        "gebruikers": len(psutil.users()),
        "top_proces": naam,
        "top_proces_cpu": naam_cpu,
    }


def verstuur(metingen):
    try:
        antwoord = requests.post(SERVER_URL, json=metingen, timeout=TIMEOUT)
        antwoord.raise_for_status()
        log.info("Verstuurd: %s | antwoord server: %s", metingen, antwoord.text)
        print("Verstuurd:", metingen)
    except requests.RequestException as fout:
        log.error("Versturen mislukt naar %s: %s", SERVER_URL, fout)
        print("FOUT bij versturen:", fout)


def main():
    log.info("Agent gestart op %s, server: %s, interval: %ss", socket.gethostname(), SERVER_URL, INTERVAL)
    print(f"Agent gestart, stuurt elke {INTERVAL}s naar {SERVER_URL} (stoppen met Ctrl+C)")
    try:
        while True:
            verstuur(verzamel_metingen())
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        log.info("Agent gestopt door gebruiker")
        print("Agent gestopt")


if __name__ == "__main__":
    main()
