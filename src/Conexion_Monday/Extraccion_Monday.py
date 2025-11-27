import requests
import os
import pandas as pd
import logging
import json
from dotenv import load_dotenv
from datetime import datetime

# Configurar logging
logging.basicConfig(level=logging.INFO)

# Cargar API Key
load_dotenv('./.env')
api_key = os.getenv('API')
if not api_key:
    raise Exception("❌ No se encontró 'API' en el archivo .env")

# Configurar conexión
url = "https://api.monday.com/v2"
headers = {"Authorization": api_key, "Content-Type": "application/json"}

# Función base para consultas GraphQL
def graphql(query: str) -> dict:
    try:
        response = requests.post(url, json={'query': query}, headers=headers)
        #response = requests.post(url, json={'query': query}, headers=headers, verify=False)
        response.raise_for_status()
        data = response.json()
        if 'errors' in data:
            raise Exception(f"GraphQL error: {data['errors']}")
        return data['data']
    except requests.RequestException as e:
        logging.error(f"Error HTTP: {e}")
        raise

# Obtener todos los tableros
def get_all_boards() -> list:
    query = '''
    {
      boards(limit: 500) {
        id
        name
      }
    }
    '''
    return graphql(query)['boards']

# Obtener columnas de un tablero
def get_board_columns(board_id: int) -> dict:
    query = f'''
    {{
      boards(ids: {board_id}) {{
        columns {{
          id
          title
        }}
      }}
    }}
    '''
    cols = graphql(query)['boards'][0]['columns']
    return {col['id']: col['title'] for col in cols}

# Obtener items (y paginar)
def get_board_items(board_id: int) -> list:
    items = []
    cursor = None
    first = True
    while True:
        if first:
            query = f'''
            {{
              boards(ids: {board_id}) {{
                items_page(limit: 100) {{
                  cursor
                  items {{
                    id name created_at updated_at
                    group {{ title }}
                    column_values {{ id text value }}
                  }}
                }}
              }}
            }}
            '''
            first = False
            page = graphql(query)['boards'][0]['items_page']
        else:
            if not cursor:
                break
            query = f'''
            {{
              next_items_page(cursor: "{cursor}") {{
                cursor
                items {{
                  id name created_at updated_at
                  group {{ title }}
                  column_values {{ id text value }}
                }}
              }}
            }}
            '''
            page = graphql(query)['next_items_page']

        items.extend(page['items'])
        cursor = page.get('cursor')
        if not cursor:
            break
    return items

# Obtener subitems
def get_subitems(parent_id: int) -> list:
    query = f'''
    {{
      items(ids: {parent_id}) {{
        subitems {{
          id name created_at updated_at
          group {{ title }}
          column_values {{ id text value }}
        }}
      }}
    }}
    '''
    return graphql(query)['items'][0]['subitems']

# Parsear columna
def parse_column_value(cv):
    if cv.get('text'):
        return cv['text']
    if cv.get('value'):
        try:
            val = json.loads(cv['value'])
            if isinstance(val, dict):
                if 'label' in val:
                    return val['label']
                if 'personsAndTeams' in val:
                    return ', '.join(p.get('name', '') for p in val['personsAndTeams'])
            return json.dumps(val)
        except:
            return cv['value']
    return 'N/A'

# Crear DataFrame del tablero
def get_board_dataframe(board_id: int) -> pd.DataFrame:
    boards = get_all_boards()
    board_name = next((b['name'] for b in boards if str(b['id']) == str(board_id)), None)

    if not board_name:
        available = [b['id'] for b in boards]
        logging.error(f"IDs disponibles: {available}")
        raise ValueError(f"No se encontró el tablero con ID {board_id}")

    logging.info(f"Extrayendo: {board_name} ({board_id})")

    column_map = get_board_columns(board_id)
    items = get_board_items(board_id)
    fecha_consulta = datetime.now().strftime('%Y-%m-%d')

    rows = []

    for it in items:
        base = {
            'ID_Tablero': board_id,
            'Nombre_Tablero': board_name,
            'Nombre_Item': it['name'],
            'Actividad': '',
            'ID_Item': it['id'],
            'Creado': it['created_at'],
            'Actualizado': it['updated_at'],
            'Grupo': it['group']['title'] if it.get('group') else '',
            'Es_Subitem': False,
            'ID_Item_Padre': '',
            'Fecha_Consulta': fecha_consulta
        }
        for cv in it['column_values']:
            base[column_map.get(cv['id'], cv['id'])] = parse_column_value(cv)
        rows.append(base)

        try:
            subitems = get_subitems(it['id'])
            for sub in subitems:
                sub_row = base.copy()
                sub_row.update({
                    'Actividad': sub['name'],
                    'ID_Item': sub['id'],
                    'Creado': sub['created_at'],
                    'Actualizado': sub['updated_at'],
                    'Es_Subitem': True,
                    'ID_Item_Padre': it['id']
                })
                for cv in sub['column_values']:
                    sub_row[column_map.get(cv['id'], cv['id'])] = parse_column_value(cv)
                rows.append(sub_row)
        except Exception as e:
            logging.warning(f"Subitems no cargados para item {it['id']}: {e}")

    return pd.DataFrame(rows)


