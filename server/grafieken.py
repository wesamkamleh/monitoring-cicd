import io
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.dates import DateFormatter  # noqa: E402

KLEUREN = ["#1565c0", "#c62828", "#2e7d32", "#ef6c00", "#6a1b9a", "#00838f"]


def naar_tijd(tekst):
    """
    >>> naar_tijd("2026-12-09 15:30:00")
    datetime.datetime(2026, 12, 9, 15, 30)
    >>> naar_tijd("onzin") is None
    True
    """
    try:
        return datetime.strptime(str(tekst)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def getal(waarde):
    """
    >>> getal(None)
    0.0
    >>> getal("12.5")
    12.5
    """
    try:
        return float(waarde)
    except (TypeError, ValueError):
        return 0.0


def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    return buf.getvalue()


def _opmaak(ax, titel, eenheid, procent=False):
    ax.set_title(titel, fontsize=11, loc="left")
    ax.set_ylabel(eenheid)
    ax.grid(True, alpha=0.3)
    ax.xaxis.set_major_formatter(DateFormatter("%H:%M"))
    if procent:
        ax.set_ylim(0, 100)


def grafiek_systeem(hostname, metingen):
    metingen = [m for m in reversed(metingen) if naar_tijd(m["tijd"])]
    tijden = [naar_tijd(m["tijd"]) for m in metingen]

    fig = Figure(figsize=(9, 5.5))
    ax1, ax2 = fig.subplots(2, 1, sharex=True)
    for veld, naam, kleur in [("cpu_perc", "CPU", KLEUREN[0]), ("mem_perc", "Geheugen", KLEUREN[1]),
                              ("disk_perc", "Schijf", KLEUREN[2])]:
        ax1.plot(tijden, [getal(m[veld]) for m in metingen], label=naam, color=kleur, linewidth=1.8)
    _opmaak(ax1, f"{hostname} - belasting", "%", procent=True)
    ax1.axhline(85, color="#c62828", linestyle="--", linewidth=0.8)
    ax1.legend(loc="upper left", fontsize=8)

    ax2.plot(tijden, [getal(m["net_in_kbs"]) for m in metingen], label="In", color=KLEUREN[4])
    ax2.plot(tijden, [getal(m["net_uit_kbs"]) for m in metingen], label="Uit", color=KLEUREN[3])
    _opmaak(ax2, "netwerkverkeer", "KB/s")
    ax2.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    return _png(fig)


def grafiek_vergelijk(per_host, veld="cpu_perc", titel="CPU-gebruik per agent"):
    fig = Figure(figsize=(9, 3.5))
    ax = fig.subplots()
    for i, (hostname, metingen) in enumerate(sorted(per_host.items())):
        metingen = [m for m in reversed(metingen) if naar_tijd(m["tijd"])]
        ax.plot([naar_tijd(m["tijd"]) for m in metingen], [getal(m[veld]) for m in metingen],
                label=hostname, color=KLEUREN[i % len(KLEUREN)], linewidth=1.8)
    _opmaak(ax, titel, "%", procent=True)
    if per_host:
        ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    return _png(fig)
