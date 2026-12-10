import os

DB_TYPE = os.environ.get("MON_DB_TYPE", "sqlite")

DB_HOST = os.environ.get("MON_DB_HOST", "localhost")
DB_GEBRUIKER = os.environ.get("MON_DB_GEBRUIKER", "monitor")
DB_WACHTWOORD = os.environ.get("MON_DB_WACHTWOORD", "")
DB_NAAM = os.environ.get("MON_DB_NAAM", "monitoring")

SQLITE_PAD = os.environ.get("MON_SQLITE_PAD", "monitoring.db")
