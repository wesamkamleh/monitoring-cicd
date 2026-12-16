import logging
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, request

import config
import db
import grafieken

MAP = Path(__file__).parent
OFFLINE_NA_SECONDEN = config.OFFLINE_NA_SECONDEN
GRENZEN = config.GRENZEN
VERPLICHT = ["hostname", "tijd", "avg_cpu_perc", "mem_perc", "disk_perc", "free_diskspace"]
NUMERIEK = ["avg_cpu_perc", "mem_perc", "disk_perc", "free_diskspace", "uptime_uur", "processen",
            "swap_perc", "cpu_kernen", "load_1m", "net_in_kbs", "net_uit_kbs", "gebruikers", "top_proces_cpu"]

logging.basicConfig(filename=MAP / config.LOGBESTAND, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("werkzeug").setLevel(logging.WARNING)
log = logging.getLogger("server")

app = Flask(__name__)


def controleer(data):
    ontbreekt = [v for v in VERPLICHT if v not in data]
    if ontbreekt:
        return f"velden ontbreken: {', '.join(ontbreekt)}"
    for veld in NUMERIEK:
        if veld in data and data[veld] is not None:
            try:
                data[veld] = float(data[veld])
            except (TypeError, ValueError):
                return f"veld {veld} is geen getal: {data[veld]!r}"
    try:
        datetime.strptime(data["tijd"], "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return f"tijd heeft een verkeerd formaat: {data['tijd']!r}"
    return None


@app.route("/management.py", methods=["POST"])
def ontvang():
    data = request.get_json(silent=True) or request.form.to_dict()
    fout = controleer(data) if data else "lege meting"
    if fout:
        log.warning("Meting geweigerd van %s: %s", request.remote_addr, fout)
        return f"Ongeldige meting: {fout}", 400

    data["ip"] = request.remote_addr
    data["ontvangen"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        db.sla_meting_op(data)
    except Exception as e:
        log.error("Opslaan in database mislukt: %s", e)
        return "Opslaan mislukt", 500

    velden = {"avg_cpu_perc": "cpu_perc", "mem_perc": "mem_perc", "disk_perc": "disk_perc"}
    hoog = [f"{k}={data[k]}" for k, g in velden.items() if data.get(k, 0) > GRENZEN[g]]
    if hoog:
        log.warning("Hoge waarde bij %s: %s", data["hostname"], ", ".join(hoog))
    log.info("Meting opgeslagen van %s (%s)", data["hostname"], request.remote_addr)
    return "Thank you!"


def met_status(m):
    m = dict(m)
    try:
        laatst = datetime.strptime(m["ontvangen"], "%Y-%m-%d %H:%M:%S")
        m["online"] = (datetime.now() - laatst).total_seconds() < OFFLINE_NA_SECONDEN
    except (KeyError, TypeError, ValueError):
        m["online"] = False
    namen = {"cpu_perc": "CPU", "mem_perc": "Geheugen", "disk_perc": "Schijf", "swap_perc": "Swap"}
    m["waarschuwingen"] = [namen[k] for k, g in GRENZEN.items() if (m.get(k) or 0) > g]
    return m


@app.route("/")
def overzicht():
    systemen = [met_status(m) for m in db.laatste_per_systeem()]
    return render_template("index.html", systemen=systemen, online=sum(s["online"] for s in systemen),
                           geschiedenis=db.geschiedenis(50), grenzen=GRENZEN)


@app.route("/systeem/<naam>")
def systeem(naam):
    info = db.systeem(naam)
    if not info:
        abort(404)
    metingen = db.metingen_van(naam, 100)
    return render_template("systeem.html", naam=naam, info=info,
                           laatste=met_status(metingen[0]), metingen=metingen,
                           stat=db.statistiek(naam))


@app.route("/agents")
def agents():
    lijst = db.per_agent(10)
    for a in lijst:
        a["status"] = met_status(a["metingen"][0]) if a["metingen"] else {"online": False, "waarschuwingen": []}
    return render_template("agents.html", agents=lijst)


@app.route("/grafieken")
def grafieken_pagina():
    return render_template("grafieken.html", hosts=[s["hostname"] for s in db.systemen()])


def _png(data):
    return Response(data, mimetype="image/png", headers={"Cache-Control": "no-store"})


@app.route("/grafiek/<naam>.png")
def grafiek_systeem(naam):
    if not db.systeem(naam):
        abort(404)
    return _png(grafieken.grafiek_systeem(naam, db.metingen_van(naam, 60)))


@app.route("/grafiek/alle/<veld>.png")
def grafiek_alle(veld):
    titels = {"cpu_perc": "CPU-gebruik per agent", "mem_perc": "Geheugengebruik per agent"}
    if veld not in titels:
        abort(404)
    per_host = {s["hostname"]: db.metingen_van(s["hostname"], 60) for s in db.systemen()}
    return _png(grafieken.grafiek_vergelijk(per_host, veld, titels[veld]))


@app.route("/api/metingen")
def api():
    return jsonify(db.geschiedenis(500))


if __name__ == "__main__":
    db.maak_tabellen()
    log.info("Server gestart (config: %s, database: %s)", config.BESTAND, config.DB_TYPE)
    app.run(host=config.HOST, port=config.POORT)
