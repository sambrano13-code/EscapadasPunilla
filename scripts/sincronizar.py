"""Baja los calendarios iCal de Airbnb y Booking y guarda solo los días
ocupados (sin datos de huéspedes) en data/disponibilidad.json.
Los links van en el secreto ICAL_FEEDS del repositorio, con este formato:
{"casa": ["https://...ics", "https://...ics"], "depto": ["https://...ics"]}
"""
import json, os, re, sys, urllib.request
from datetime import date, datetime, timezone, timedelta

feeds = json.loads(os.environ["ICAL_FEEDS"])
salida = {"actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
hoy = date.today()
errores = 0

def fecha(valor):
    m = re.search(r"(\d{4})(\d{2})(\d{2})", valor)
    return date(int(m[1]), int(m[2]), int(m[3])) if m else None

for prop, urls in feeds.items():
    rangos = []
    for url in urls:
        if "airbnb" in url:
            continue  # cuenta de Airbnb dada de baja: solo se usa Booking
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 EscapadaPunilla-sync"})
            texto = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        except Exception as e:
            print(f"[{prop}] no se pudo bajar un calendario: {e}", file=sys.stderr)
            errores += 1
            continue
        texto = re.sub(r"\r?\n[ \t]", "", texto)  # desplegar líneas cortadas
        for ev in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", texto, re.S):
            ini = re.search(r"^DTSTART[^:]*:(.+)$", ev, re.M)
            fin = re.search(r"^DTEND[^:]*:(.+)$", ev, re.M)
            if not ini:
                continue
            a = fecha(ini[1]); b = fecha(fin[1]) if fin else a + timedelta(days=1)
            if a and b and b > hoy:
                rangos.append([max(a, hoy), b])
    rangos.sort()
    unidos = []
    for a, b in rangos:
        if unidos and a <= unidos[-1][1]:
            unidos[-1][1] = max(unidos[-1][1], b)
        else:
            unidos.append([a, b])
    salida[prop] = [[a.isoformat(), b.isoformat()] for a, b in unidos]
    print(f"[{prop}] {len(unidos)} periodos ocupados")

if errores:
    # Si falla algún calendario no tocamos el archivo, para no mostrar libres días que están ocupados
    sys.exit("Falló la descarga de algún calendario; se mantiene la disponibilidad anterior.")
os.makedirs("data", exist_ok=True)
with open("data/disponibilidad.json", "w") as f:
    json.dump(salida, f, ensure_ascii=False, indent=1)
