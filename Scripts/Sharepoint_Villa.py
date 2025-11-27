import os, ssl, urllib3, msal
from io import BytesIO
from msal import SerializableTokenCache
from urllib.parse import urlparse
from office365.sharepoint.client_context import ClientContext
from office365.runtime.client_request_exception import ClientRequestException


from dotenv import load_dotenv
import os

# Cargar archivo .env
load_dotenv()

TENANT_ID = os.getenv("TENANT_ID")
CLIENT_ID = os.getenv("CLIENT_ID")
SITE_URL  = os.getenv("SITE_URL")


ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

#TENANT_ID  ="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
#CLIENT_ID  ="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
#site_url   ="https://besifrah.sharepoint.com/sites/VILLAMBCLOGISTICA"

host = urlparse(SITE_URL).netloc
authority = f"https://login.microsoftonline.com/{TENANT_ID}"
scopes = [f"https://{host}/AllSites.Read"]

cache_path = os.path.join(os.getenv("LOCALAPPDATA", "."), "msal_cache_sharepoint.json")
cache = SerializableTokenCache()

if os.path.exists(cache_path):
    cache.deserialize(open(cache_path, "r", encoding="utf-8").read())

app = msal.PublicClientApplication(CLIENT_ID, authority=authority, token_cache=cache)
accounts = app.get_accounts()
result = app.acquire_token_silent(scopes, account=accounts[0]) if accounts else None

if not result:
    flow = app.initiate_device_flow(scopes=scopes)
    print(flow["message"])
    result = app.acquire_token_by_device_flow(flow)

if "access_token" not in result:
    raise RuntimeError("Error OAuth:", result)

open(cache_path, "w", encoding="utf-8").write(cache.serialize())
access_token = result["access_token"]

# ✅ ✅ ✅ AUTENTICACIÓN CORRECTA PARA OFFICE365 REST
class TokenAuth:
    def __init__(self, token): 
        self._token = token
    def authenticate_request(self, request):
        request.headers["Authorization"] = f"Bearer {self._token}"

ctx = ClientContext(site_url, TokenAuth(access_token))

# =======================
#   DESCARGA ARCHIVOS
# =======================
#https://besifrah.sharepoint.com/sites/VILLAMBCLOGISTICA/Documentos%20compartidos/Inteligencia%20Negocios/TRACKING_RETAIL.xlsx

ruta_remota_base = "/sites/VILLAMBCLOGISTICA/Documentos compartidos/Inteligencia Negocios/"
ruta_local_dir   = r"Output_Data_csv\Archivo_Sharepoint.csv"

os.makedirs(ruta_local_dir, exist_ok=True)

#for nombre in ["TRACKING_RETAIL.xlsx", "BANBIFME.xlsx"]:
for nombre in ["TRACKING_RETAIL.xlsx"]:    
    ruta_remota = f"{ruta_remota_base}/{nombre}"
    ruta_local  = os.path.join(ruta_local_dir, nombre)

    try:
        file = ctx.web.get_file_by_server_relative_url(ruta_remota)
        stream = BytesIO()
        file.download(stream).execute_query()

        with open(ruta_local, "wb") as f:
            f.write(stream.getbuffer())

        print(f"✅ Descargado: {ruta_local}")

    except ClientRequestException as e:
        print(f"❌ Error descargando {nombre}: {e}")
