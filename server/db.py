import sqlite3
from pathlib import Path

import config

MAP = Path(__file__).parent

KOLOMMEN = ["cpu_perc", "cpu_kernen", "load_1m", "mem_perc", "swap_perc", "disk_perc",
            "disk_vrij_gb", "net_in_kbs", "net_uit_kbs", "uptime_uur", "processen",
            "gebruikers", "top_proces", "top_proces_cpu"]

VELDEN = {"avg_cpu_perc": "cpu_perc", "free_diskspace": "disk_vrij_gb"}

TABELLEN_MARIADB = [
    """CREATE TABLE IF NOT EXISTS systemen (
        hostname       VARCHAR(100) PRIMARY KEY,
        os             VARCHAR(100),
        ip             VARCHAR(45),
        eerste_gezien  DATETIME,
        laatst_gezien  DATETIME
    )""",
    """CREATE TABLE IF NOT EXISTS metingen (
        id             INT AUTO_INCREMENT PRIMARY KEY,
        hostname       VARCHAR(100) NOT NULL,
        tijd           DATETIME NOT NULL,
        ontvangen      DATETIME NOT NULL,
        cpu_perc FLOAT, cpu_kernen INT, load_1m FLOAT,
        mem_perc FLOAT, swap_perc FLOAT,
        disk_perc FLOAT, disk_vrij_gb FLOAT,
        net_in_kbs FLOAT, net_uit_kbs FLOAT,
        uptime_uur FLOAT, processen INT, gebruikers INT,
        top_proces VARCHAR(100), top_proces_cpu FLOAT,
        INDEX idx_host_tijd (hostname, tijd),
        FOREIGN KEY (hostname) REFERENCES systemen(hostname)
    )""",
]

TABELLEN_SQLITE = [
    TABELLEN_MARIADB[0],
    TABELLEN_MARIADB[1].replace("INT AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
                       .replace("INDEX idx_host_tijd (hostname, tijd),\n", ""),
    "CREATE INDEX IF NOT EXISTS idx_host_tijd ON metingen (hostname, tijd)",
]


def verbind():
    if config.DB_TYPE == "sqlite":
        conn = sqlite3.connect(MAP / config.SQLITE_PAD)
        conn.row_factory = sqlite3.Row
        return conn
    import pymysql
    return pymysql.connect(host=config.DB_HOST, user=config.DB_GEBRUIKER,
                           password=config.DB_WACHTWOORD, database=config.DB_NAAM,
                           cursorclass=pymysql.cursors.DictCursor, autocommit=False)


def _sql(query):
    return query.replace("%s", "?") if config.DB_TYPE == "sqlite" else query


def _rijen(cur):
    return [dict(r) for r in cur.fetchall()]


def maak_tabellen():
    conn = verbind()
    cur = conn.cursor()
    for q in (TABELLEN_SQLITE if config.DB_TYPE == "sqlite" else TABELLEN_MARIADB):
        cur.execute(q)
    conn.commit()
    conn.close()


def sla_meting_op(data):
    conn = verbind()
    cur = conn.cursor()
    try:
        if config.DB_TYPE == "sqlite":
            cur.execute("""INSERT INTO systemen (hostname, os, ip, eerste_gezien, laatst_gezien)
                           VALUES (?, ?, ?, ?, ?)
                           ON CONFLICT(hostname) DO UPDATE SET
                             os=excluded.os, ip=excluded.ip, laatst_gezien=excluded.laatst_gezien""",
                        (data["hostname"], data.get("os"), data.get("ip"), data["ontvangen"], data["ontvangen"]))
        else:
            cur.execute("""INSERT INTO systemen (hostname, os, ip, eerste_gezien, laatst_gezien)
                           VALUES (%s, %s, %s, %s, %s)
                           ON DUPLICATE KEY UPDATE
                             os=VALUES(os), ip=VALUES(ip), laatst_gezien=VALUES(laatst_gezien)""",
                        (data["hostname"], data.get("os"), data.get("ip"), data["ontvangen"], data["ontvangen"]))

        waarden = {VELDEN.get(k, k): v for k, v in data.items()}
        kolommen = ["hostname", "tijd", "ontvangen"] + KOLOMMEN
        cur.execute(_sql("""INSERT INTO metingen (hostname, tijd, ontvangen, cpu_perc, cpu_kernen, load_1m,
                             mem_perc, swap_perc, disk_perc, disk_vrij_gb, net_in_kbs, net_uit_kbs,
                             uptime_uur, processen, gebruikers, top_proces, top_proces_cpu)
                             VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""),
                    [waarden.get(k) for k in kolommen])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _lees(query, params=()):
    conn = verbind()
    cur = conn.cursor()
    cur.execute(_sql(query), params)
    rijen = _rijen(cur)
    conn.close()
    for r in rijen:
        for k in ("tijd", "ontvangen", "eerste_gezien", "laatst_gezien"):
            if k in r and r[k] is not None:
                r[k] = str(r[k])[:19]
    return rijen


def laatste_per_systeem():
    return _lees("""SELECT s.hostname, s.os, s.ip, s.eerste_gezien, s.laatst_gezien, m.*
                    FROM systemen s
                    JOIN metingen m ON m.id = (SELECT MAX(id) FROM metingen WHERE hostname = s.hostname)
                    ORDER BY s.hostname""")


def geschiedenis(aantal=50):
    return _lees("""SELECT m.*, s.os FROM metingen m JOIN systemen s ON s.hostname = m.hostname
                    ORDER BY m.id DESC LIMIT %s""", (aantal,))


def metingen_van(hostname, aantal=100):
    return _lees("SELECT * FROM metingen WHERE hostname = %s ORDER BY id DESC LIMIT %s", (hostname, aantal))


def systeem(hostname):
    rijen = _lees("SELECT * FROM systemen WHERE hostname = %s", (hostname,))
    return rijen[0] if rijen else None


def statistiek(hostname):
    rijen = _lees("""SELECT COUNT(*) AS aantal, AVG(cpu_perc) AS cpu_gem, MAX(cpu_perc) AS cpu_max,
                            AVG(mem_perc) AS mem_gem, MAX(mem_perc) AS mem_max
                     FROM metingen WHERE hostname = %s AND tijd >= %s""",
                  (hostname, _gisteren()))
    return rijen[0]


def _gisteren():
    from datetime import datetime, timedelta
    return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")


def systemen():
    return _lees("SELECT * FROM systemen ORDER BY hostname")


def totaal_statistiek(hostname):
    stat = _lees("""SELECT COUNT(*) AS aantal,
                           AVG(cpu_perc) AS cpu_gem, MAX(cpu_perc) AS cpu_max,
                           AVG(mem_perc) AS mem_gem, MAX(mem_perc) AS mem_max,
                           MIN(disk_vrij_gb) AS disk_min, MAX(processen) AS proc_max,
                           MIN(tijd) AS eerste, MAX(tijd) AS laatste
                    FROM metingen WHERE hostname = %s""", (hostname,))[0]
    top = _lees("""SELECT top_proces, COUNT(*) AS keer FROM metingen
                   WHERE hostname = %s AND top_proces IS NOT NULL AND top_proces <> '-'
                   GROUP BY top_proces ORDER BY keer DESC LIMIT 1""", (hostname,))
    stat["top_proces"] = top[0]["top_proces"] if top else None
    stat["top_keer"] = top[0]["keer"] if top else 0
    return stat


def per_agent(aantal=10):
    return [{"info": s, "stat": totaal_statistiek(s["hostname"]),
             "metingen": metingen_van(s["hostname"], aantal)} for s in systemen()]
