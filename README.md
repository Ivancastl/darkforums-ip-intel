# 🗺️ DarkForums IP Intelligence Map

Herramienta OSINT para visualizar y mapear IPs en un mapa interactivo oscuro. Geolocalización offline con GeoLite2 + enriquecimiento con ipinfo.io al hacer clic.

![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python)
![Flask](https://img.shields.io/badge/Flask-3.x-black?logo=flask)
![Leaflet](https://img.shields.io/badge/Leaflet.js-1.9-green?logo=leaflet)

---

## ✨ Funciones

- 🌍 Mapa oscuro interactivo con clustering de marcadores
- 🔍 Búsqueda de username con autocompletado en tiempo real
- 📌 Filtro de mapa por actor — clic en sugerencia → solo sus IPs
- 🏢 Detalle enriquecido al clic: ciudad, ISP, timezone, hostname
- 🚫 Deduplicación automática de IPs por actor
- 🗺️ Mini mapa de ubicación exacta en el panel lateral
- 🌐 Filtro por país

---

## 📋 Requisitos

- Python 3.8+
- **No necesitas ninguna API key.** El mapa base (Esri / OpenStreetMap) y el detalle de IP
  (ipwho.is → ip-api.com) son gratuitos y sin registro. Leaflet se sirve local desde `static/vendor/`.
- Opcional: token de https://ipinfo.io (si lo pones, se usa primero; si falla, cae a las APIs gratis)
  
---

## 🚀 Instalación

### 1. Clonar

```bash
git clone https://github.com/Ivancastl/darkforums-ip-intel.git
cd darkforums-ip-intel
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. (Opcional) Token de ipinfo.io

No es necesario. Si quieres usarlo: regístrate en https://ipinfo.io/signup y ponlo en la
variable `IPINFO_TOKEN` o pégalo cuando el programa lo pida. Sin token (Enter) se usan
**ipwho.is** e **ip-api.com**, gratuitas y sin registro.

### 4. Correr

```bash
python flask_app.py
```

```
🔑 Token ipinfo.io OPCIONAL (oculto, Enter = usar APIs gratuitas):
==========================================================
  IP Intelligence Map
  DB      : C:\...\ips.db  ✓
  GeoIP   : C:\...\GeoLite2-Country.mmdb  ✓
  Detalle : ipwho.is → ip-api.com (gratis)
  Mapa    : 114,505 pines · 183 países · 4,884 sin geolocalizar
  URL     : http://127.0.0.1:5000
==========================================================
```

Abre la URL que imprime. Si el puerto 5000 está ocupado por otra app, usa automáticamente
el siguiente libre (5001, 5002…). También puedes fijarlo con `PORT=5050 python flask_app.py`.

### Mapas base incluidos (sin API key)

Selector de capas arriba a la izquierda: **Oscuro (Esri)** (default), **OSM oscuro**,
OpenStreetMap, Calles (Esri), Satélite (Esri). Si un proveedor no responde se cambia solo al siguiente.

> CARTO `dark_all` ya no se usa: ahora sin key muestra "API KEY REQUIRED" sobre el mapa.

---



## 🔒 Privacidad

Nunca compartas tu token públicamente.

---

## 📄 Licencia

MIT
