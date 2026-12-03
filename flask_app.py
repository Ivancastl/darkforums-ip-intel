import os, sys, hashlib, ipaddress, getpass, sqlite3, threading
from collections import OrderedDict
from flask import Flask, render_template, jsonify, request

# Consola de Windows (cp1252) revienta con emojis al imprimir → forzar UTF-8
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    import geoip2.database
    import geoip2.errors
    GEOIP_AVAILABLE = True
except ImportError:
    GEOIP_AVAILABLE = False
    print("⚠️  Instala: pip install geoip2")

try:
    import requests as req_lib
except ImportError:
    req_lib = None
    print("⚠️  Instala: pip install requests  (sin esto no hay detalle de IP)")

# ── Token ipinfo (OPCIONAL) — sin token se usan APIs gratuitas sin registro ──
IPINFO_TOKEN = os.environ.get("IPINFO_TOKEN", "").strip() or None

# ── Rutas — ajusta si tus archivos están en otra carpeta ────────────────────
BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
DB_PATH   = os.path.join(BASE_DIR, "ips.db")
MMDB_PATH = os.path.join(BASE_DIR, "GeoLite2-Country.mmdb")

app = Flask(__name__)

# ── GeoIP singleton ──────────────────────────────────────────────────────────
_geo_reader = None
def get_geo_reader():
    global _geo_reader
    if not GEOIP_AVAILABLE:
        return None
    if _geo_reader is None and os.path.exists(MMDB_PATH):
        _geo_reader = geoip2.database.Reader(MMDB_PATH)
    return _geo_reader

# (lat, lon) del centro del país. Tercer valor opcional = radio de dispersión
# en grados (países pequeños necesitan menos, si no los pines caen en el mar).
COUNTRY_COORDS = {
    "AF":(33.93,67.71),"AL":(41.15,20.17,.5),"DZ":(28.03,1.66),"AO":(-11.20,17.87),
    "AR":(-38.42,-63.62),"AM":(40.07,45.04,.5),"AU":(-25.27,133.77),"AT":(47.52,14.55,1),
    "AZ":(40.14,47.58,.8),"BD":(23.68,90.35,1),"BE":(50.50,4.47,.5),"BJ":(9.31,2.32,1),
    "BR":(-14.23,-51.93),"BG":(42.73,25.49,1),"BF":(12.36,-1.56),"BI":(-3.37,29.92,.4),
    "CM":(3.85,11.50),"CA":(56.13,-106.35),"CF":(6.61,20.94),"TD":(15.45,18.73),
    "CL":(-35.67,-71.54,1),"CN":(35.86,104.20),"CO":(4.57,-74.30),"CD":(-4.03,21.76),
    "CR":(9.75,-83.75,.5),"CI":(7.54,-5.55,1),"HR":(45.10,15.20,.6),"CU":(21.52,-77.78,1),
    "CY":(35.13,33.43,.3),"CZ":(49.82,15.47,1),"DK":(56.26,9.50,.7),"DO":(18.74,-70.16,.5),
    "EC":(-1.83,-78.18,1),"EG":(26.82,30.80),"SV":(13.79,-88.90,.3),"EE":(58.60,25.01,.7),
    "ET":(9.14,40.49),"FI":(61.92,25.75),"FR":(46.23,2.21),"GA":(-0.80,11.61,1),
    "GM":(13.44,-15.31,.2),"GE":(42.31,43.36,.6),"DE":(51.17,10.45),"GH":(7.95,-1.02,1),
    "GR":(39.07,21.82,1),"GT":(15.78,-90.23,.7),"GN":(9.95,-11.24,1),"HT":(18.97,-72.29,.4),
    "HN":(15.20,-86.24,.7),"HU":(47.16,19.50,1),"IS":(64.96,-19.02,1),"IN":(20.59,78.96),
    "ID":(-0.79,113.92),"IR":(32.43,53.69),"IQ":(33.22,43.68),"IE":(53.41,-8.24,.8),
    "IL":(31.05,34.85,.4),"IT":(41.87,12.57,1.5),"JM":(18.11,-77.30,.3),"JP":(36.20,138.25,1.5),
    "JO":(30.59,36.24,.7),"KZ":(48.02,66.92),"KE":(-0.02,37.91),"KP":(40.34,127.51,1),
    "KR":(35.91,127.77,.8),"KW":(29.31,47.48,.3),"KG":(41.20,74.77,1),"LA":(19.86,102.50,1),
    "LV":(56.88,24.60,.7),"LB":(33.85,35.86,.3),"LY":(26.34,17.23),"LT":(55.17,23.88,.7),
    "LU":(49.82,6.13,.15),"MG":(-18.77,46.87),"MW":(-13.25,34.30,1),"MY":(4.21,101.97,1.5),
    "ML":(17.57,-3.99),"MR":(21.01,-10.94),"MX":(23.63,-102.55),"MD":(47.41,28.37,.5),
    "MN":(46.86,103.85),"ME":(42.71,19.37,.3),"MA":(31.79,-7.09,1.5),"MZ":(-18.67,35.53),
    "MM":(16.87,96.41),"NA":(-22.96,18.49),"NP":(28.39,84.12,1),"NL":(52.13,5.29,.5),
    "NZ":(-40.90,174.89,1.5),"NI":(12.87,-85.21,.7),"NE":(17.61,8.08),"NG":(9.08,8.68),
    "NO":(60.47,8.47),"OM":(21.51,55.92,1.5),"PK":(30.38,69.35),"PA":(8.54,-80.78,.5),
    "PY":(-23.44,-58.44,1.5),"PE":(-9.19,-75.02),"PH":(12.88,121.77,1.5),"PL":(51.92,19.15,1.5),
    "PT":(39.40,-8.22,.8),"QA":(25.35,51.18,.3),"RO":(45.94,24.97,1.5),"RU":(61.52,105.32),
    "SA":(23.89,45.08),"SN":(14.50,-14.45,1),"RS":(44.02,21.01,.8),"SL":(8.46,-11.78,.6),
    "SO":(5.15,46.20),"ZA":(-30.56,22.94),"SS":(4.86,31.57),"ES":(40.46,-3.75,1.5),
    "LK":(7.87,80.77,.6),"SD":(12.86,30.22),"SE":(60.13,18.64),"CH":(46.82,8.23,.4),
    "SY":(34.80,38.99,1),"TW":(23.70,120.96,.5),"TJ":(38.86,71.28,1),"TZ":(-6.37,34.89),
    "TH":(15.87,100.99,1.5),"TG":(8.62,0.82,.5),"TN":(33.89,9.54,1),"TR":(38.96,35.24),
    "TM":(38.97,59.56),"UG":(1.37,32.29,1),"UA":(48.38,31.17),"AE":(23.42,53.85,.6),
    "GB":(55.38,-3.44,1.5),"US":(37.09,-95.71),"UY":(-32.52,-55.77,1),"UZ":(41.38,64.59),
    "VE":(6.42,-66.59),"VN":(14.06,108.28,1.5),"YE":(15.55,48.52),"ZM":(-13.13,27.85),
    "ZW":(-19.02,29.15),
    # Faltaban (antes ~5,300 IPs se descartaban, sobre todo HK y SG)
    "HK":(22.32,114.17,.08),"SG":(1.35,103.82,.06),"KH":(12.57,104.99,1),"SK":(48.67,19.70,.6),
    "SC":(-4.68,55.49,.05),"PS":(31.95,35.23,.15),"BO":(-16.29,-63.59,2),"MK":(41.61,21.75,.4),
    "SI":(46.15,14.99,.3),"BY":(53.71,27.95,1.5),"BA":(43.92,17.68,.5),"XK":(42.60,20.90,.2),
    "BH":(26.07,50.56,.05),"AD":(42.55,1.60,.03),"BS":(25.03,-77.40,.3),"LI":(47.17,9.56,.03),
    "MC":(43.74,7.42,.01),"MO":(22.20,113.54,.02),"MT":(35.94,14.38,.05),"MU":(-20.35,57.55,.1),
    "BM":(32.32,-64.76,.03),"BT":(27.51,90.43,.4),"BN":(4.54,114.73,.2),"RW":(-1.94,29.87,.4),
    "MV":(3.20,73.22,.1),"TT":(10.69,-61.22,.1),"IM":(54.24,-4.55,.05),"BZ":(17.19,-88.50,.3),
    "CW":(12.17,-68.99,.05),"PR":(18.22,-66.59,.2),"RE":(-21.12,55.54,.1),"MQ":(14.64,-61.02,.05),
    "DM":(15.41,-61.37,.05),"KM":(-11.88,43.87,.1),"KY":(19.31,-81.25,.05),"GU":(13.44,144.79,.05),
    "VG":(18.42,-64.64,.03),"AW":(12.52,-69.97,.03),"GF":(3.93,-53.13,.5),"SX":(18.04,-63.07,.01),
    "CG":(-0.23,15.83,1),"SZ":(-26.52,31.47,.2),"GD":(12.26,-61.60,.03),"AX":(60.18,19.92,.1),
    "PW":(7.51,134.58,.05),"MH":(7.13,171.18,.05),"GI":(36.14,-5.35,.01),"PM":(46.94,-56.27,.03),
    "NC":(-20.90,165.62,.3),"ER":(15.18,39.78,.6),"PG":(-6.31,143.96,1.5),"ST":(0.19,6.61,.05),
    "GG":(49.47,-2.59,.02),"LR":(6.43,-9.43,.5),"JE":(49.21,-2.13,.02),"BB":(13.19,-59.54,.03),
    "BW":(-22.33,24.68,1.5),"FJ":(-17.71,178.07,.3),"GY":(4.86,-58.93,1),"SR":(3.92,-56.03,.6),
    "LS":(-29.61,28.23,.3),"DJ":(11.83,42.59,.3),"FO":(61.89,-6.91,.1),"CV":(16.00,-24.01,.2),
    "AG":(17.06,-61.80,.03),"KN":(17.36,-62.78,.03),"LC":(13.91,-60.98,.03),"VC":(12.98,-61.29,.03),
    "VI":(18.34,-64.90,.03),"TL":(-8.87,125.73,.3),"SB":(-9.65,160.16,.5),"VU":(-15.38,166.96,.4),
    "WS":(-13.76,-172.10,.1),"TO":(-21.18,-175.20,.1),"GL":(71.71,-42.60,3),"GQ":(1.65,10.27,.3),
    "GW":(11.80,-15.18,.3),"SM":(43.94,12.46,.01),"VA":(41.90,12.45,.005),
    "PF":(-17.68,-149.41,.2),"GP":(16.27,-61.55,.1),"YT":(-12.83,45.17,.05),"FM":(7.43,150.55,.3),
    "KI":(1.87,-157.36,.3),"AS":(-14.27,-170.13,.05),"MP":(15.10,145.67,.05),"TC":(21.69,-71.80,.1),
    "AI":(18.22,-63.07,.02),"MS":(16.74,-62.19,.02),"BQ":(12.18,-68.24,.05),"MF":(18.08,-63.05,.01),
    "BL":(17.90,-62.83,.01),"IO":(-6.34,71.88,.05),"FK":(-51.80,-59.52,.5),"SH":(-15.97,-5.71,.05),
}

def _jitter(ip, iso):
    """Dispersión determinista: la misma IP cae siempre en el mismo punto."""
    c = COUNTRY_COORDS[iso]
    lat, lon = c[0], c[1]
    r = c[2] if len(c) > 2 else 2.5
    h = hashlib.md5(ip.encode()).digest()
    dlat = (h[0] / 255 * 2 - 1) * r
    dlon = (h[1] / 255 * 2 - 1) * r
    return round(lat + dlat, 4), round(lon + dlon, 4)

def geo_country(ip):
    """(iso, nombre) usando GeoLite2 offline. Usa registered_country si falta country."""
    reader = get_geo_reader()
    if not reader:
        return None, None
    try:
        resp = reader.country(ip)
    except Exception:
        return None, None
    iso  = resp.country.iso_code or resp.registered_country.iso_code
    name = resp.country.name or resp.registered_country.name or iso
    return iso, name

# ── DB ───────────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ── Caché geo de todo el dataset (se arma 1 vez, ~1 s) ──────────────────────
# Antes: se geolocalizaban solo las primeras N filas y DESPUÉS se filtraba por
# país → al elegir un país casi no salían pines. Ahora se filtra sobre todo.
_cache_lock = threading.Lock()
_cache = None   # {"entries": [...], "countries": [...], "skipped": int}

def get_cache():
    global _cache
    if _cache is not None:
        return _cache
    with _cache_lock:
        if _cache is not None:
            return _cache
        conn = get_db()
        rows = conn.execute(
            "SELECT DISTINCT ip, username FROM data WHERE ip IS NOT NULL AND ip <> ''"
        ).fetchall()
        conn.close()

        ip_geo, entries, skipped = {}, [], 0
        country_ips = {}
        for ip, username in rows:
            ip = ip.strip()
            if ip not in ip_geo:
                iso, name = geo_country(ip)
                ip_geo[ip] = (iso, name) if iso in COUNTRY_COORDS else (None, None)
                if iso in COUNTRY_COORDS:
                    country_ips.setdefault(iso, {"iso": iso, "name": name, "count": 0})["count"] += 1
            iso, name = ip_geo[ip]
            if not iso:
                skipped += 1
                continue
            lat, lon = _jitter(ip, iso)
            entries.append({"ip": ip, "username": username or "",
                            "iso": iso, "country": name, "lat": lat, "lon": lon})

        _cache = {
            "entries": entries,
            "ip_geo": ip_geo,
            "countries": sorted(country_ips.values(), key=lambda x: -x["count"]),
            "skipped": skipped,
        }
        return _cache

def group_entries(entries):
    points = {}
    for e in entries:
        g = points.setdefault(e["iso"], {"iso": e["iso"], "country": e["country"],
                                         "entries": []})
        g["entries"].append({"ip": e["ip"], "username": e["username"],
                             "lat": e["lat"], "lon": e["lon"]})
    return list(points.values())

def _int_arg(name, default, lo, hi):
    try:
        return max(lo, min(int(request.args.get(name, default)), hi))
    except (TypeError, ValueError):
        return default

# ── Rutas ────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("map.html")

@app.route("/api/stats")
def api_stats():
    try:
        conn  = get_db()
        total = conn.execute("SELECT COUNT(*) FROM data").fetchone()[0]
        uniq  = conn.execute("SELECT COUNT(DISTINCT ip) FROM data").fetchone()[0]
        conn.close()
        return jsonify({"total": total, "unique_ips": uniq})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/ips")
def api_ips():
    c_filter = request.args.get("country", "").strip().upper()
    q_filter = request.args.get("q", "").strip().lower()
    limit    = _int_arg("limit", 10000, 1, 150000)
    try:
        cache = get_cache()
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    sel = cache["entries"]
    if c_filter:
        sel = [e for e in sel if e["iso"] == c_filter]
    if q_filter:
        sel = [e for e in sel if q_filter in e["username"].lower()]
    available = len(sel)
    return jsonify({"points": group_entries(sel[:limit]),
                    "shown": min(limit, available), "available": available,
                    "skipped": cache["skipped"]})

@app.route("/api/search-users")
def search_users():
    q = request.args.get("q", "").strip().lower()
    if not q:
        return jsonify([])
    q_like = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    try:
        conn = get_db()
        rows = conn.execute(r"""
            SELECT username,
                   COUNT(DISTINCT ip) AS ip_count,
                   COUNT(*)           AS total_records
            FROM data
            WHERE LOWER(username) LIKE ? ESCAPE '\'
            GROUP BY username
            ORDER BY ip_count DESC
            LIMIT 30
        """, (f"%{q_like}%",)).fetchall()
        conn.close()
        return jsonify([{"username": r["username"], "ip_count": r["ip_count"],
                         "total": r["total_records"]} for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/user-ips/<path:username>")
def user_ips(username):
    try:
        cache = get_cache()
        conn = get_db()
        rows = conn.execute(
            "SELECT DISTINCT ip FROM data WHERE username = ? AND ip IS NOT NULL", (username,)
        ).fetchall()
        conn.close()
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    entries = []
    for (ip,) in rows:
        ip = ip.strip()
        iso, name = cache["ip_geo"].get(ip) or geo_country(ip)
        if iso not in COUNTRY_COORDS:
            continue
        lat, lon = _jitter(ip, iso)
        entries.append({"ip": ip, "username": username, "iso": iso,
                        "country": name, "lat": lat, "lon": lon})
    return jsonify({"username": username, "points": group_entries(entries),
                    "total_ips": len(rows)})

# ── Detalle de IP: APIs GRATUITAS sin registro ───────────────────────────────
#   1) ipinfo.io   (solo si hay IPINFO_TOKEN válido)
#   2) ipwho.is    (gratis, sin key, HTTPS)
#   3) ip-api.com  (gratis, sin key, 45 req/min)
#   4) GeoLite2 local (solo país) si todo lo anterior falla
UA = {"User-Agent": "ip-intel-map/1.0"}
_detail_cache = OrderedDict()
_DETAIL_MAX = 5000

def _from_ipinfo(ip):
    if not IPINFO_TOKEN:
        return None
    r = req_lib.get(f"https://ipinfo.io/{ip}/json", params={"token": IPINFO_TOKEN},
                    headers=UA, timeout=5)
    d = r.json()
    if r.status_code != 200 or "error" in d or d.get("bogon"):
        return None
    return {"city": d.get("city"), "region": d.get("region"), "country": d.get("country"),
            "country_name": None, "org": d.get("org"), "timezone": d.get("timezone"),
            "hostname": d.get("hostname"), "loc": d.get("loc"), "source": "ipinfo.io"}

def _from_ipwhois(ip):
    r = req_lib.get(f"https://ipwho.is/{ip}", headers=UA, timeout=5)
    d = r.json()
    if r.status_code != 200 or not d.get("success"):
        return None
    conn = d.get("connection") or {}
    org = conn.get("org") or conn.get("isp")
    if conn.get("asn"):
        org = f"AS{conn['asn']} {org or ''}".strip()
    tz = d.get("timezone") or {}
    lat, lon = d.get("latitude"), d.get("longitude")
    return {"city": d.get("city"), "region": d.get("region"),
            "country": d.get("country_code"), "country_name": d.get("country"),
            "org": org, "timezone": tz.get("id") if isinstance(tz, dict) else tz,
            "hostname": None, "loc": f"{lat},{lon}" if lat is not None else None,
            "source": "ipwho.is"}

def _from_ipapi(ip):
    r = req_lib.get(f"http://ip-api.com/json/{ip}", headers=UA, timeout=5, params={
        "fields": "status,message,country,countryCode,regionName,city,lat,lon,timezone,isp,org,as,reverse"})
    d = r.json()
    if r.status_code != 200 or d.get("status") != "success":
        return None
    return {"city": d.get("city"), "region": d.get("regionName"),
            "country": d.get("countryCode"), "country_name": d.get("country"),
            "org": d.get("as") or d.get("org") or d.get("isp"), "timezone": d.get("timezone"),
            "hostname": d.get("reverse") or None,
            "loc": f"{d['lat']},{d['lon']}" if d.get("lat") is not None else None,
            "source": "ip-api.com"}

def lookup_ip(ip):
    if ip in _detail_cache:
        _detail_cache.move_to_end(ip)
        return dict(_detail_cache[ip])
    data = None
    if req_lib and ipaddress.ip_address(ip).is_global:
        for fn in (_from_ipinfo, _from_ipwhois, _from_ipapi):
            try:
                data = fn(ip)
            except Exception:
                data = None
            if data:
                break
    if not data:
        iso, name = geo_country(ip)
        data = {"city": None, "region": None, "country": iso, "country_name": name,
                "org": None, "timezone": None, "hostname": None, "loc": None,
                "source": "GeoLite2 (offline)"}
    data["ip"] = ip
    if data["source"] != "GeoLite2 (offline)":   # no cachear fallos de red
        _detail_cache[ip] = data
        if len(_detail_cache) > _DETAIL_MAX:
            _detail_cache.popitem(last=False)
    return dict(data)

@app.route("/api/ip-detail/<path:ip>")
def ip_detail(ip):
    try:
        ip = str(ipaddress.ip_address(ip.strip()))
    except ValueError:
        return jsonify({"error": "IP inválida"}), 400
    try:
        data = lookup_ip(ip)
        conn  = get_db()
        users = conn.execute(
            "SELECT username, MAX(hostname) AS hostname FROM data "
            "WHERE ip = ? GROUP BY username", (ip,)
        ).fetchall()
        conn.close()
        data["db_users"] = [{"username": u["username"], "hostname": u["hostname"]}
                            for u in users]
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/countries")
def api_countries():
    try:
        return jsonify(get_cache()["countries"])
    except Exception:
        return jsonify([])

# ── Main ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # Solo preguntar en consola interactiva real (en Windows NUL también es "tty",
    # por eso se revisa stdout también) — si no, getpass se queda colgado.
    if (not IPINFO_TOKEN and "--no-token" not in sys.argv
            and sys.stdin and sys.stdin.isatty() and sys.stdout.isatty()):
        try:
            IPINFO_TOKEN = getpass.getpass(
                "🔑 Token ipinfo.io OPCIONAL (oculto, Enter = usar APIs gratuitas): ").strip() or None
        except Exception:
            IPINFO_TOKEN = None

    # Puerto: env PORT o 5000; si está ocupado (p.ej. otra app Flask) usa el siguiente libre
    import socket
    port = int(os.environ.get("PORT", 5000))
    for _ in range(20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                break
        print(f"⚠️  Puerto {port} ocupado por otra app → probando {port + 1}")
        port += 1

    print(f"\n{'='*58}")
    print("  IP Intelligence Map")
    print(f"  DB      : {DB_PATH}  {'✓' if os.path.exists(DB_PATH) else '✗ NO EXISTE'}")
    print(f"  GeoIP   : {MMDB_PATH}  {'✓' if os.path.exists(MMDB_PATH) else '✗ NO EXISTE'}")
    print(f"  Detalle : {'ipinfo.io → ' if IPINFO_TOKEN else ''}ipwho.is → ip-api.com (gratis)")
    try:
        c = get_cache()
        print(f"  Mapa    : {len(c['entries']):,} pines · {len(c['countries'])} países "
              f"· {c['skipped']:,} sin geolocalizar")
    except Exception as e:
        print(f"  ✗ Error cargando datos: {e}")
    print(f"  URL     : http://127.0.0.1:{port}")
    print(f"{'='*58}\n")
    app.run(debug=False, host="127.0.0.1", port=port, threaded=True)
