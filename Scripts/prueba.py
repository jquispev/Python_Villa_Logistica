# download_today_attachments_renamed.py
"""
Descarga SOLO los adjuntos que llegaron HOY (según TIMEZONE) en TODO el buzón,
filtrando por nombre (contiene cualquiera de los términos en TARGET_SUBSTRINGS)
y guardando con nombre controlado por mapeo DEST_NAME_MAP (p.ej. Empleados.xlsx,
Cobertura.xlsx, Nomina.xlsx). Si no hay mapeo, usa DEST_BASENAME.

Requisitos:
pip install msal requests python-dotenv
"""

import os
import sys
import base64
import json
import datetime as dt
from zoneinfo import ZoneInfo
import requests
import msal
from dotenv import load_dotenv

# =========================
#  .env / Config
# =========================
load_dotenv()

TENANT_ID    = os.getenv("TENANT_ID")
CLIENT_ID    = os.getenv("CLIENT_ID")
SAVE_DIR     = os.getenv("SAVE_DIR", "./Adjuntos")
TIMEZONE     = os.getenv("TIMEZONE", "America/Lima")
ONLY_UNREAD  = os.getenv("ONLY_UNREAD", "false").lower() == "true"

# --- Filtros por SUBSTRING desde .env ---
#  Ej: TARGET_SUBSTRINGS=Empleados,Cobertura,Nomina
_target_substr_env = os.getenv("TARGET_SUBSTRINGS", "")
TARGET_SUBSTRINGS = [s.strip() for s in _target_substr_env.split(",") if s.strip()]

# --- Mapa de nombre de salida por término (substr -> basename)
#  Ej: DEST_NAME_MAP=Empleados:Empleados,Cobertura:Cobertura,Nomina:Nomina
def parse_map(env_val: str) -> dict[str, str]:
    out = {}
    for pair in env_val.split(","):
        pair = pair.strip()
        if not pair or ":" not in pair:
            continue
        k, v = pair.split(":", 1)
        k, v = k.strip(), v.strip()
        if k and v:
            out[k.lower()] = v
    return out

DEST_NAME_MAP = parse_map(os.getenv("DEST_NAME_MAP", ""))

# Parámetros de renombre
DEST_BASENAME   = os.getenv("DEST_BASENAME", "Empleados").strip()
ADD_TODAY_DATE  = os.getenv("ADD_TODAY_DATE", "false").lower() == "true"
DATE_FORMAT     = os.getenv("DATE_FORMAT", "%Y-%m-%d")
OVERWRITE       = os.getenv("OVERWRITE", "true").lower() == "true"  # true = reemplaza si existe

if not TENANT_ID or not CLIENT_ID:
    print("❌ Falta TENANT_ID o CLIENT_ID en .env"); sys.exit(1)

AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
GRAPH     = "https://graph.microsoft.com/v1.0"
SCOPES    = ["Mail.Read"]  # no incluir scopes reservados

os.makedirs(SAVE_DIR, exist_ok=True)

# =========================
#  Utilidades HTTP
# =========================
def gget(url, token, params=None):
    r = requests.get(url, headers={"Authorization": f"Bearer {token}"}, params=params, timeout=60)
    r.raise_for_status()
    return r

def gpatch(url, token, payload):
    r = requests.patch(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=60,
    )
    r.raise_for_status()
    return r

# =========================
#  Auth con caché
# =========================
CACHE_FILE = os.path.join(os.path.dirname(__file__), "token_cache.bin")

def load_cache():
    cache = msal.SerializableTokenCache()
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cache.deserialize(f.read())
        except Exception:
            pass
    return cache

def save_cache(cache: msal.SerializableTokenCache):
    if cache.has_state_changed:
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            f.write(cache.serialize())

def acquire_token_device_code():
    cache = load_cache()
    app = msal.PublicClientApplication(CLIENT_ID, authority=AUTHORITY, token_cache=cache)

    accts = app.get_accounts()
    if accts:
        res = app.acquire_token_silent(scopes=SCOPES, account=accts[0])
        if res and "access_token" in res:
            save_cache(cache); return res["access_token"]

    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        raise RuntimeError(f"Device flow error: {flow}")
    print(f"➡️ Abre {flow['verification_uri']} y escribe el código: {flow['user_code']}")
    res = app.acquire_token_by_device_flow(flow)
    if "access_token" not in res:
        raise RuntimeError(f"Auth error: {json.dumps(res, indent=2)}")
    save_cache(cache); return res["access_token"]

# =========================
#  Fechas: ventana de HOY en local → UTC
# =========================
def today_window_utc(tz_name: str) -> tuple[dt.datetime, dt.datetime]:
    tz = ZoneInfo(tz_name)
    now_local = dt.datetime.now(tz)
    start_local = dt.datetime(year=now_local.year, month=now_local.month, day=now_local.day, tzinfo=tz)  # 00:00 local
    end_local = now_local  # hasta ahora
    # Convertir a UTC
    start_utc = start_local.astimezone(dt.UTC)
    end_utc = end_local.astimezone(dt.UTC)
    return start_utc, end_utc

# =========================
#  Helpers de nombre
# =========================
def match_and_dest(original_name: str) -> tuple[bool, str | None]:
    """
    True/False y basename de salida según el término que coincida
    en TARGET_SUBSTRINGS. Si hay mapeo en DEST_NAME_MAP, úsalo; si no, DEST_BASENAME.
    """
    if not original_name or not TARGET_SUBSTRINGS:
        return (False, None)
    low = original_name.lower()
    for term in TARGET_SUBSTRINGS:
        if term.lower() in low:
            return (True, DEST_NAME_MAP.get(term.lower(), DEST_BASENAME))
    return (False, None)

def build_destination_path(original_name: str, dest_basename: str) -> str:
    """
    Crea el nombre destino preservando la extensión del adjunto original.
    - Si ADD_TODAY_DATE=true ⇒ <dest_basename>_YYYY-MM-DD.xlsx
    - Si OVERWRITE=false y existe, agrega sufijos _1, _2...
    """
    _, ext = os.path.splitext(original_name)
    tz = ZoneInfo(TIMEZONE)
    today = dt.datetime.now(tz).strftime(DATE_FORMAT) if ADD_TODAY_DATE else ""
    base = dest_basename + (f"_{today}" if today else "")
    path = os.path.join(SAVE_DIR, base + ext)

    if OVERWRITE:
        return path

    if os.path.exists(path):
        i = 1
        while True:
            alt = os.path.join(SAVE_DIR, f"{base}_{i}{ext}")
            if not os.path.exists(alt):
                return alt
            i += 1
    return path

# =========================
#  Lógica principal
# =========================
def list_messages_today_with_attachments(token):
    """
    Recorre TODO el buzón (/me/messages), trae solo con adjuntos y filtra
    por la ventana de HOY (en cliente), con paginación.
    """
    start_utc, end_utc = today_window_utc(TIMEZONE)
    print(f"🗓️ Ventana HOY ({TIMEZONE}): {start_utc.isoformat()}Z -> {end_utc.isoformat()}Z (UTC)")

    url = f"{GRAPH}/me/messages"
    params = {
        "$select": "id,subject,receivedDateTime,from,isRead,hasAttachments",
        "$top": 50,
        "$filter": "hasAttachments eq true" + (" and isRead eq false" if ONLY_UNREAD else ""),
    }

    items = []
    pages = 0
    while True:
        data = gget(url, token, params=params).json()
        page = data.get("value", [])
        pages += 1

        for m in page:
            if not m.get("hasAttachments"):
                continue
            rdt = m.get("receivedDateTime")
            try:
                rdt_dt = dt.datetime.strptime(rdt, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC)
            except Exception:
                rdt_dt = None
            if rdt_dt and (start_utc <= rdt_dt <= end_utc):
                items.append(m)

        next_link = data.get("@odata.nextLink")
        if not next_link:
            break
        url, params = next_link, None  # nextLink ya incluye los params

        if len(items) >= 1000:  # corte de seguridad
            break

    print(f"🔎 Mensajes con adjuntos HOY: {len(items)} (páginas: {pages})")
    return items

def list_attachments_paged(token, message_id):
    url = f"{GRAPH}/me/messages/{message_id}/attachments"
    all_atts = []
    while True:
        data = gget(url, token).json()
        all_atts.extend(data.get("value", []))
        next_link = data.get("@odata.nextLink")
        if not next_link:
            break
        url = next_link
    return all_atts

def save_attachments_today(token, message_id, include_inline=False):
    atts = list_attachments_paged(token, message_id)
    if not atts:
        print("   (sin adjuntos)")
        return 0

    saved = 0
    for a in atts:
        atype = a.get("@odata.type", "")
        is_inline = a.get("isInline", False)
        name = a.get("name", "adjunto")
        print(f"   · adjunto: {name} | tipo: {atype} | inline: {is_inline}")

        if is_inline and not include_inline:
            continue

        if atype == "#microsoft.graph.fileAttachment" and a.get("contentBytes"):
            ok, dest_base = match_and_dest(name)
            if not ok:
                continue  # no coincide con Empleados/Cobertura/Nomina (o lo que definas)

            path = build_destination_path(name, dest_base)  # nombre controlado por mapeo/env
            if OVERWRITE and os.path.exists(path):
                tmp = path + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(base64.b64decode(a["contentBytes"]))
                os.replace(tmp, path)  # reemplazo atómico
            else:
                with open(path, "wb") as f:
                    f.write(base64.b64decode(a["contentBytes"]))
            print(f"     ✅ Guardado: {path}")
            saved += 1

    return saved

def mark_as_read(token, message_id):
    url = f"{GRAPH}/me/messages/{message_id}"
    gpatch(url, token, {"isRead": True})

def main():
    token = acquire_token_device_code()

    msgs = list_messages_today_with_attachments(token)

    total_files = 0
    for i, m in enumerate(msgs, 1):
        mid = m["id"]
        subj = m.get("subject", "")
        frm  = (m.get("from") or {}).get("emailAddress", {}).get("address", "")
        rdt  = m.get("receivedDateTime", "")
        print(f"\n[{i}/{len(msgs)}] [{rdt}] De: {frm} | Asunto: {subj}")

        n = save_attachments_today(token, mid, include_inline=False)
        total_files += n

        if ONLY_UNREAD and n > 0:
            try:
                mark_as_read(token, mid)
            except Exception as e:
                print(f"⚠️ No se pudo marcar como leído: {e}")

    print(f"\n🎯 Adjuntos guardados HOY: {total_files}")

if __name__ == "__main__":
    main()
