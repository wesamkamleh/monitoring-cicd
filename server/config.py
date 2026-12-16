import os
from pathlib import Path

import yaml

MAP = Path(__file__).parent
BESTAND = Path(os.environ.get("MON_CONFIG", MAP / "server.yml"))

with open(BESTAND, encoding="utf-8") as f:
    instellingen = yaml.safe_load(f)

server = instellingen["server"]
database = instellingen["database"]

HOST = server["host"]
POORT = int(server["poort"])
LOGBESTAND = server["logbestand"]
OFFLINE_NA_SECONDEN = int(server["offline_na_seconden"])
GRENZEN = instellingen["grenzen"]

DB_TYPE = database["type"]
SQLITE_PAD = database["sqlite_pad"]
DB_HOST = database["host"]
DB_GEBRUIKER = database["gebruiker"]
DB_NAAM = database["naam"]
DB_WACHTWOORD = os.environ.get("MON_DB_WACHTWOORD", "")
