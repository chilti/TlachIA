# Guía de Entorno Local, Túnel SSH y Mapeo de Rutas (Para Desarrollo)

> **Propósito:** Documentar cómo levantar el entorno local de desarrollo (máquina de Ramiro u otro colaborador) conectándose a la infraestructura del C3 / `dinamica1` mediante túnel SSH, y listar las rutas fijas detectadas en los proyectos hermanos para evitar fallos entre Windows y Linux.

---

## 1. Conexión mediante Túnel SSH (ClickHouse + MCPs + APIs)

Cuando trabajes fuera de la red interna/VPN del C3, utiliza el comando descrito en `guia_puertos_servicios_tunel_ssh.md` para mapear los servicios de `dinamica1` y del clúster ClickHouse (`10.90.0.87`) hacia tu máquina local (`127.0.0.1`):

```bash
ssh -N -L 18124:10.90.0.87:8124 -L 9000:10.90.0.87:9000 -L 8123:127.0.0.1:8123 -L 9001:127.0.0.1:9001 -L 7474:127.0.0.1:7474 -L 7687:127.0.0.1:7687 -L 6333:127.0.0.1:6333 -L 6334:127.0.0.1:6334 -L 5011:127.0.0.1:5011 -L 5012:127.0.0.1:5012 -L 8002:127.0.0.1:8002 -L 8010:127.0.0.1:8010 -L 8011:127.0.0.1:8011 -L 8012:127.0.0.1:8012 -L 8013:127.0.0.1:8013 -L 8014:127.0.0.1:8014 -L 8015:127.0.0.1:8015 -L 8016:127.0.0.1:8016 -L 8098:127.0.0.1:8098 <tu_usuario>@dinamica1.fciencias.unam.mx
```

### Ajuste en `TlachIA/.env` cuando usas el Túnel SSH

En `TlachIA/.env`, el valor por defecto apunta directo a la IP interna (`10.90.0.87:8124`). **Si estás conectado vía túnel SSH desde tu máquina**, cambia estas líneas en tu `.env` local:

```dotenv
# Modo Túnel SSH (desde máquina local)
CH_HOST=127.0.0.1
CH_PORT=18124
CLICKHOUSE_HOST=127.0.0.1
CLICKHOUSE_PORT=18124
OPENALEX_LOCAL_API=http://127.0.0.1:5012
OPENALEX_API_URL=http://127.0.0.1:5012

# Servidores MCP ya activos detrás del túnel en dinamica1
MCP_KNOMAP_URL=http://127.0.0.1:8010/sse
MCP_PLMETRIX_URL=http://127.0.0.1:8012/sse
MCP_REVISTASLATAM_URL=http://127.0.0.1:8013/sse
MCP_TOPICS_URL=http://127.0.0.1:8014/sse
MCP_OPENALEX_URL=http://127.0.0.1:8015/sse
```

> **Nota:** Si levantas un MCP nuevo localmente (por ejemplo `sos_tlachiametrics` en desarrollo en el puerto `8018`), ese correrá directamente en tu máquina (`http://127.0.0.1:8018/sse`) sin túnel, conectándose a ClickHouse a través de `127.0.0.1:18124`.

---

## 2. Cómo correr `TlachIA-Agentic` (LibreChat en Docker) con el Túnel SSH

`TlachIA-Agentic` corre en Docker Compose (`../TlachIA-Agentic/docker-compose.yml`). Si lo levantas en tu máquina usando el túnel SSH, ten en cuenta **3 puntos críticos**:

1. **Acceso a los MCPs y al túnel desde dentro de Docker:**
   - Los contenedores Docker no ven el `127.0.0.1` de tu laptop como propio; deben usar **`http://host.docker.internal:<puerto>`**.
   - Por defecto `ssh -L 18124:...` escucha solo en `127.0.0.1` del host. Si quieres que un contenedor Docker (como `clickhouse-mcp`) use el túnel de tu máquina, o bien:
     - Apuntas LibreChat al `ClickHouse-OpenAlex` que ya viene por el túnel en `http://host.docker.internal:8002/mcp` (en `librechat.yaml`), **o**
     - Ejecutas el túnel exponiendo en la interfaz del puente Docker (`-L 0.0.0.0:18124:10.90.0.87:8124` solo si estás en red confiable) y configuras `CH_REMOTE_HOST=host.docker.internal` y `CH_REMOTE_PORT=18124` en `TlachIA-Agentic/.env`.
2. **Ruta absoluta Linux en `TlachIA-Agentic/librechat-compose.yml` (línea 57):**
   - Actualmente tiene:
     ```yaml
     source: /mnt/expansion/desplegados/sos-mcp-services/.agents/skills/openalex-mexico-clickhouse
     ```
   - En Windows o fuera del servidor `dinamica1`, `docker compose up` fallará. Cámbialo (o parametrizalo) a ruta relativa:
     ```yaml
     source: ${SOS_SKILLS_MOUNT:-../sos-mcp-services/.agents/skills/openalex-mexico-clickhouse}
     ```
3. **Host interno de `gpt-oss-120b` (`librechat-compose.yml`, línea 9):**
   - El compose mapea `"gptoss.c3.unam.mx:10.90.0.114"`. Esa IP `10.90.0.114` solo es alcanzable dentro de la VPN del C3. Si en tu máquina no tienes ruta directa a `10.90.0.114`, usa el perfil **Google Gemini** (`GEMINI_API_KEY`) durante el desarrollo local o agrega un reenvío en el túnel SSH.

---

## 3. Auditoría de Rutas Fijas en los Proyectos Hermanos

Al clonar todos los repositorios dentro de una carpeta padre común (ej. `C:\Users\ramiro\Proyectos\` o `~/Proyectos/`), mantén la estructura paralela indicada en `TlachIA.code-workspace`:

```text
Proyectos/
├── TlachIA/
├── sinapsisai/
├── tlachia-metrics/
├── knomap/
├── sos-mcp-services/
└── TlachIA-Agentic/
```

A continuación el detalle de qué archivos en los proyectos hermanos aún contienen rutas fijas y cómo afectan (o no) al nuevo prototipo:

| Proyecto | Estado del Núcleo | Rutas Fijas Detectadas (y qué hacer) |
| :--- | :--- | :--- |
| **`TlachIA`** | **Limpio** | Todo se configura por `.env` (`backend/app/config.py`) y rutas relativas en `TlachIA.code-workspace`. |
| **`tlachia-metrics`** | **Limpio** (`openalex_indicators_engine/`) | • `api/routers/scopus_search.py:63`: tiene fallback a `/mnt/expansion/desplegados/Topics/data/scopus_subareas.json`, pero primero busca `data/scopus_subareas.json` dentro del propio repo (presente).<br>• `scripts/debug_*.py` y `scripts/test_*.py`: tienen `/mnt/expansion/desplegados/TlachIA-Metrics`, pero son scripts auxiliares y no afectan a la librería instalada con `pip install -e`. |
| **`knomap`** | **Limpio** (`knomap_engine` vía `pip install -e`) | • `engine/semantic_engine.py:62,661`: si no encuentra `.env` en `knomap/` o cwd, cae a `c:\Users\jlja\Documents\Proyectos\RAGs\.env`. Asegúrate de tener `.env` en la raíz o variables ya cargadas antes de llamarlo.<br>• `engine/skills/*/scripts/*.py`: tienen `KNOMAP_ENGINE_DIR = "/home/labsom/knomap/engine"` (no usados si se importa `knomap_engine` desde Python).<br>• `docker-compose.yml:46`: monta `/mnt/expansion/dockers_drives/knomap_data` (solo aplica si levantas el compose antiguo de KnoMap). |
| **`sos-mcp-services`** | **Mixto** *(requiere parametrización en Fase 4)* | • `services/knomap/mcp_server.py` y `tools/som_tools.py`: traen `c:\Users\jlja\...` y `/home/labsom/...` como fallback, pero priorizan la carpeta local `services/knomap/engine` (y en Fase 4 pasarán a `import knomap_engine`).<br>• `services/topics/tools/fronts_tools.py:8-9`: `CACHE_FRONTS_DIR` y `CACHE_TEMAS_DIR` apuntan a `/mnt/expansion/desplegados/Topics/data/...` (si no existen en local, consulta ClickHouse, pero conviene moverlos a `.env`).<br>• `agent/` (`base_agent.py`, `supervisor_agent.py`, `visualizer_agent.py`, `artifact_manager.py`, `episodic_memory.py`, `skill_manager.py`, `tools_interpreter.py`): contiene múltiples rutas `/home/jlja/...`, `/home/sinapsisai/...`, `/mnt/expansion/...`. **No lo necesitamos** porque la interfaz agéntica se resuelve con `TlachIA-Agentic` (LibreChat) + servidores MCP. |
| **`TlachIA-Agentic`** | **1 ruta crítica en Compose** | • `librechat-compose.yml:57`: volumen absoluto `/mnt/expansion/desplegados/sos-mcp-services/.agents/skills/openalex-mexico-clickhouse` (cambiar a ruta relativa antes de correr `docker compose up` en máquina local). |
| **`sinapsisai`** | **Solo referencia** | Contiene múltiples rutas `/home/sinapsisai/...`, `/mnt/expansion/...` y `C:\Users\jlja\...` en `agent/`, `api/routers/auth_curation.py` e `ingestion/`. **No se importa ni se ejecuta desde `TlachIA`**: solo se reutiliza el diseño de `tlachia_unam/PROPUESTA_TLACHIA_UNAM.md` y el catálogo de tablas `database/schemas.md`. |

---

## 4. Checklist Inicial para Levantar en Otra Máquina

1. Clonar los 6 repositorios en una misma carpeta `Proyectos/`.
2. Abrir `TlachIA/TlachIA.code-workspace`.
3. Crear entorno virtual Python (`>= 3.10`) y ejecutar desde `TlachIA/`:
   ```bash
   pip install -e ../tlachia-metrics --no-build-isolation --no-deps
   pip install -e ../knomap --no-build-isolation --no-deps
   pip install -e ./backend --no-build-isolation --no-deps
   ```
4. Copiar `TlachIA/.env.example` a `TlachIA/.env`, colocar credenciales y configurar `CH_HOST=127.0.0.1` / `CH_PORT=18124` si se usa el túnel SSH.
5. Levantar el túnel SSH y ejecutar `python tests/test_phase0_imports.py` para validar los motores locales.
6. Correr el backend base con `uvicorn app.main:app --app-dir backend --reload --port 8000` y probar `GET http://localhost:8000/api/v1/health`.
