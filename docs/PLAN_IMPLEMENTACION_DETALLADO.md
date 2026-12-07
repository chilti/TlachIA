# Plan Detallado de Implementación de Software: Prototipo Unificado TlachIA

> **Propósito:** Guía técnica ejecutable (Fases 0 a 5) para construir el prototipo unificado **TlachIA**, ensamblando la plantilla institucional de 7 Dimensiones Estratégicas (`sinapsisai/tlachia_unam`), el motor de indicadores (`tlachia-metrics`), el motor topológico SOM/UMAP (`knomap`), los microservicios y visualizaciones (`sos-mcp-services`) y la interfaz conversacional (`TlachIA-Agentic` / LibreChat).  
> **Alcance:** Exclusivamente ingeniería de software, arquitectura de datos, APIs, interfaz web, servicios MCP y pruebas.

---

## 1. Mapa del Workspace y Reutilización de Repositorios

El archivo `TlachIA.code-workspace` agrupa los repositorios que colaboran en este prototipo. **Ningún repositorio origen se reescribe desde cero**: se reutilizan como paquetes editables, servicios MCP o fuente de componentes UI.

| Repositorio | Rol en el Prototipo Unificado | Qué se Reutiliza | Qué se Depreca / No se Integra |
| :--- | :--- | :--- | :--- |
| **`TlachIA`** *(este repo)* | Proyecto integrador ligero (`backend/`, `frontend/`, `sql/`, `tests/`) | Orquesta el nuevo portal web unificado, los DDL consolidados y las pruebas de integración. | — |
| **`sinapsisai`** | Diseño de referencia (`tlachia_unam/PROPUESTA_TLACHIA_UNAM.md`) y esquemas (`database/schemas.md`) | Estructura de 7 Dimensiones, contrato `tenant_config`, consolidación de motores, patrón de vistas materializadas y bloque SNII (`Dimensión 6`). | Neo4j, Qdrant, DuckDB (`analytics_cache.duckdb`), los 3 SQLite dispersos y el endpoint monolítico `/api/hierarchy/metrics`. |
| **`tlachia-metrics`** | Motor analítico principal (`openalex_indicators_engine`, instalado en modo editable) | `TlachIAMetricsEngine`, `ClickHousePushdownEngine`, 5 cubos `rag.cube_*`, `wos_parser.py` (AST WoS), `scopus_search.py`, `pubmed_search.py`, `citations.py`, exportadores `.xlsx`/`.parquet`/`.zip` y componentes React (`ScopusControls`, `PubmedControls`, `MetricsConfigTab`, `TablePreviewTab`, `CitingWorksModal`, `CorpusManagerModal`). | Cola en archivos JSON (`data/jobs/`) y control de acceso por whitelist fija en `.env` como única capa de auth. |
| **`knomap`** | Motor topológico y semántico (`knomap_engine`, instalado en modo editable) | `SOMSolver` (PyTorch CUDA con fallback CPU), `detect_hardware`, `run_umap`, `recommend_training_epochs`, `compute_weight_drift`, `semantic_engine`, `main_engine`. | Empaquetado Electron / instaladores de escritorio. |
| **`sos-mcp-services`** | Capa MCP HTTP/SSE + generadores visuales + biblioteca de *skills* | `services/openalex/tools/viz_tools.py` (15+ gráficos Plotly/PyVis), `services/knomap`, `services/topics` (Leiden/AMI), `services/plmetrix` (Lotka/Bradford/Price), `services/revistaslatam` y `.agents/skills/`. | Rutas absolutas (`/home/...`, `/mnt/expansion/...`), `services/openproject`, `mattermost` y SQL abierto sin restricciones para usuarios externos. |
| **`TlachIA-Agentic`** | Interfaz conversacional y observabilidad LLM | LibreChat (`librechat.yaml`, artefactos laterales, `skills`, `mcpServers`), Langfuse (trazas y tokens), `clickhouse-mcp`, plantillas `templates/00..04` y suite `e2e/` Playwright. | Acceso de escritura o DDL desde `clickhouse-mcp`. |

---

## 2. Arquitectura Técnica y Reglas de Ingeniería

```mermaid
flowchart TB
    subgraph FE ["Frontend Unificado (TlachIA/frontend + TlachIA-Agentic)"]
        UI_EXEC["Portal React (Vite)\n7 Dimensiones + Benchmarking + Corpus Builder + Visor SOM/UMAP"]
        UI_CHAT["LibreChat (:3080)\nCopiloto Agéntico + Panel de Artefactos + Langfuse"]
    end

    subgraph API ["Backend Principal (TlachIA/backend - FastAPI)"]
        GW["Routers Modulares /api/v1/*\ntenants · institutions · benchmark · corpus · topology"]
        ENG["openalex_indicators_engine\n(editable desde ../tlachia-metrics)"]
        KNO["knomap_engine\n(editable desde ../knomap)"]
        VIZ["viz_adapter.py\n(envuelve viz_tools de ../sos-mcp-services -> Plotly JSON)"]
        QUEUE["job_worker.py\n(Semáforos: max 2 Pushdown, max 1 GPU)"]
    end

    subgraph MCP ["Capa MCP HTTP/SSE (../sos-mcp-services)"]
        MCP_TM["sos_tlachiametrics (:8018 - Nuevo)"]
        MCP_OX["sos_openalex (:8015) · sos_topics (:8014) · sos_knomap (:8010)"]
        MCP_OT["sos_plmetrix (:8012) · sos_revistaslatam (:8013) · clickhouse-mcp (:8002 readonly)"]
    end

    subgraph DATA ["Persistencia Consolidada (2 Motores)"]
        CH[("ClickHouse (rag)\n• works_flat (global) · works_academic_all\n• cube_*_yearly (5 cubos existentes)\n• inst_*_mv (4 vistas institucionales nuevas)")]
        SQL[("tlachia_core.db (SQLite / migrable a PostgreSQL)\n• tenant_configs · snii_padron · registered_users\n• user_saved_corpus · computation_jobs · topology_cache")]
    end

    UI_EXEC --> GW
    GW --> ENG & KNO & VIZ & QUEUE & SQL
    ENG & KNO --> CH
    UI_CHAT --> MCP_TM & MCP_OX & MCP_OT
    MCP_TM --> ENG
    MCP_OX & MCP_OT --> CH
```

### Reglas Estrictas de Implementación
1. **Cero duplicación de fórmulas:** Nunca reescribir cálculos de FWCI, percentiles, 6 vías OA, APC USD ni ahorro Diamante en SQL suelto dentro de rutas nuevas; reutilizar `openalex_indicators_engine` o vistas materializadas con exactamente las mismas definiciones documentadas en `tlachia-metrics/docs/INDICATORS_DICTIONARY.md`.
2. **Cero `JOIN`s relacionales en ClickHouse:** Todas las consultas sobre `rag.works_flat` deben usar `ARRAY JOIN` local y funciones de arreglo (`has`, `arrayExists`, `arrayCount`), respetando `max_threads=4` y `max_memory_usage=8GB`.
3. **Configuración por `.env`:** Cero credenciales en código fuente y cero rutas absolutas de servidor (`/home/...`, `/mnt/...`).
4. **Separación de latencias:** Las vistas de las 7 Dimensiones deben leer de vistas materializadas/cubos (`< 100 ms`). Todo cálculo pesado (`ClickHousePushdownEngine`, `SOMSolver`, `run_umap`) debe pasar por la cola asíncrona (`job_worker.py`) con caché en disco.
5. **Modo Dual de Despliegue (Suite Completa vs. Portal Institucional Transferible):** La misma base de código debe poder desplegarse tanto como suite completa multi-institución (`PORTAL_MODE=suite`) como **portal oficial dedicado y transferible a una institución específica** (`PORTAL_MODE=institutional` + `LOCKED_TENANT_SLUG=unam`, p. ej. bajo un dominio `.unam.mx`), desacoplando la vista de las 7 Dimensiones de los módulos avanzados y aislando el acceso a datos detrás de `institution_service.py`.

---

## 3. Estado Actual: Fase 0 (Completada)

La Fase 0 ya dejó preparado el repositorio `TlachIA/` para empezar a programar la Fase 1:
- **Guía de túnel SSH y rutas para entorno local:** ver [docs/ENTORNO_RAMIRO_Y_RUTAS.md](ENTORNO_RAMIRO_Y_RUTAS.md) (incluye mapeo de puertos con `127.0.0.1:18124`, ajustes para Docker `TlachIA-Agentic` y auditoría completa de rutas fijas en los repositorios hermanos).
- **Empaquetado editable:**
  - `knomap/pyproject.toml` y `knomap/engine/__init__.py` creados para exponer `knomap_engine`.
  - Instalados en modo editable: `../tlachia-metrics` (`openalex-indicators-engine`), `../knomap` (`knomap-engine`) y `./backend` (`tlachia-unified-backend`).
- **Esqueleto base creado en `TlachIA/`:**
  - `.gitignore`, `.env.example`, `README.md`
  - `backend/pyproject.toml`, `backend/app/config.py`, `backend/app/main.py` (`/api/v1/health`)
  - `sql/.gitkeep`, `frontend/README.md`, `tests/test_phase0_imports.py`
- **Seguridad en `sos-mcp-services`:** limpiadas las contraseñas hardcodeadas de `shared/config.py` y de los 8 scripts CLI de skills para leer desde `.env`.

---

## 4. Fase 1 — Capa de Datos Consolidada (`TlachIA/sql/`)

**Objetivo:** Crear las vistas materializadas institucionales en ClickHouse (`rag`) y la base relacional única `tlachia_core.db`.

### 1.1. Vistas Materializadas en ClickHouse (`sql/materialized_views.sql`)
Tomando como base las columnas reales de `rag.works_flat` (`institution_rors`, `institution_ids`, `publication_year`, `cited_by_count`, `fwci`, `percentile`, `is_top_10`, `is_top_1`, `is_oa`, `oa_status`, `apc_paid_usd`, `apc_list_usd`, `is_doaj_indexed`, `is_core_journal`, `is_retracted`, `is_paratext`, `all_country_codes`, `topic_id`, `topic`, `subfield`, `field`, `domain`, `sdg_ids`, `type`) y el patrón de `tlachia-metrics/scripts/create_cubes_ddl.py`:

1. **`rag.inst_annual_mv`** (`ENGINE = SummingMergeTree`, `ORDER BY (institution_ror, publication_year, doc_type)`):
   - Acumuladores: `doc_count`, `cits_sum`, `docs_cited_sum`, `fwci_sum`, `percentile_sum`, `top_10_sum`, `top_1_sum`, `oa_total_sum`, `diamond_sum`, `gold_sum`, `hybrid_sum`, `green_sum`, `bronze_sum`, `closed_sum`, `doaj_sum`, `cwts_core_sum`, `intl_collab_sum`, `domestic_collab_sum`, `global_south_sum`, `industry_sum`, `apc_paid_usd_sum`, `apc_docs_count`, `diamond_savings_usd_sum`, `retracted_sum`, `paratext_sum`.
   - Alimenta las **Dimensiones 1 y 2** (KPIs Hero, evolución dual 1980–2026, 6 vías OA, tipos documentales, gasto APC y ahorro Diamante).
2. **`rag.inst_topics_mv`** (`ENGINE = SummingMergeTree`, `ORDER BY (institution_ror, publication_year, domain, field, subfield, topic)`):
   - Acumuladores: `doc_count`, `cits_sum`, `fwci_sum`, `top_10_sum`.
   - Alimenta la **Dimensión 3** (Sunburst de 4 niveles, índice de Gini temático y evolución temporal).
3. **`rag.inst_sdg_mv`** (`ENGINE = SummingMergeTree`, `ORDER BY (institution_ror, publication_year, sdg_id)`):
   - Acumuladores: `doc_count`, `cits_sum`, `fwci_sum`, `top_10_sum`.
   - Alimenta la **Dimensión 5** (Matriz de los 17 ODS).
4. **`rag.inst_collab_mv`** (`ENGINE = SummingMergeTree`, `ORDER BY (institution_ror, publication_year, partner_type, partner_code)`):
   - Donde `partner_type` distingue `'country'` (`all_country_codes`) vs `'institution'` (`institution_rors`).
   - Acumuladores: `doc_count`, `cits_sum`, `fwci_sum`.
   - Alimenta la **Dimensión 4** (Mapa coroplético mundial y ranking dual de socios nacionales/internacionales).

### 1.2. Script de Poblado Controlado (`sql/populate_inst_mvs.py`)
- Seguir exactamente la estrategia *Zero-Impact* de `tlachia-metrics/scripts/populate_static_cubes.py`:
  - Procesamiento año por año (`--start-year` / `--end-year`).
  - `SETTINGS max_threads = 4, max_memory_usage = 8589934592`.
  - Pausa (`--cooldown-seconds 2.0`) entre años e idempotencia por partición/año.
  - Desanidado con `ARRAY JOIN institution_rors AS institution_ror` filtrado a `institution_ror != ''`.

### 1.3. Base Relacional Única `tlachia_core.db` (`sql/init_core_db.py`)
Crear módulo `backend/app/db/core_store.py` (SQLite inicialmente, esquema compatible con PostgreSQL) con las siguientes tablas:
- **`tenant_configs`**: `slug TEXT PRIMARY KEY`, `name TEXT`, `short_name TEXT`, `entity_scope TEXT` (`university` | `faculty` | `institute`), `ror_id TEXT`, `openalex_id TEXT`, `snii_match_json TEXT`, `branding_json TEXT`, `features_json TEXT`, `is_active INTEGER`, `created_at DATETIME`.
- **`snii_padron`**: `id INTEGER PRIMARY KEY`, `year INTEGER`, `curp_hash TEXT`, `full_name TEXT`, `institution TEXT`, `dependency TEXT`, `subdependency TEXT`, `snii_level TEXT`, `knowledge_area TEXT`, `orcid TEXT`, `openalex_id TEXT` + índices en `(institution, dependency, subdependency)`.
- **`registered_users`** y **`user_packages`** y **`user_saved_corpus`**: migrando el esquema de `tlachia-metrics/api/db_users.py`.
- **`computation_jobs`**: `job_id TEXT PRIMARY KEY`, `job_type TEXT` (`pushdown` | `som` | `umap`), `owner_orcid TEXT`, `tenant_slug TEXT`, `status TEXT` (`queued` | `running` | `completed` | `failed`), `progress INTEGER`, `stage TEXT`, `params_json TEXT`, `result_path TEXT`, `error_message TEXT`, `created_at DATETIME`, `updated_at DATETIME`.
- **`topology_cache`**: `cache_key TEXT PRIMARY KEY`, `method TEXT` (`som` | `umap`), `source_ref TEXT`, `artifact_dir TEXT`, `metrics_json TEXT`, `created_at DATETIME`.

### 1.4. Seed Inicial (`sql/seed_tenants_and_snii.py`)
- Cargar al menos 5 tenants de prueba: `unam`, `unam-fciencias`, `cinvestav`, `uam` y `usp` (este último con `show_snii_subdependencies_preview: false`).
- Importar el archivo oficial del padrón SNII vigente hacia `snii_padron` (normalizando mayúsculas y acentos para match confiable con `snii_match_json`).

**Verificación Fase 1:**
- Ejecutar consultas de prueba contra las 4 tablas `inst_*_mv` para `https://ror.org/01tmp8f25` (UNAM) comprobando tiempos `< 100 ms` y verificar que `snii_padron` devuelve el desglose real de niveles sin proporciones fijas.

---

## 5. Fase 2 — Backend Modular Unificado (`TlachIA/backend/`)

**Objetivo:** Exponer en FastAPI los endpoints de la plantilla narrativa, benchmarking, motor ad-hoc `tlachia-metrics`, adaptadores Plotly y worker GPU/CPU de `knomap`.

### 2.1. Estructura de Módulos en `backend/app/`
```text
backend/app/
├── main.py                  # Monta routers, CORS, GZip, startup/shutdown de workers
├── config.py                # Ya creado (Fase 0)
├── db/
│   ├── clickhouse.py        # Cliente ClickHouse gobernado (envuelve GentleQueryEngine)
│   └── core_store.py        # Acceso SQLite a tlachia_core.db
├── routers/
│   ├── auth.py              # ORCID OAuth 2.0 (adaptado de tlachia-metrics/api/routers/auth.py)
│   ├── tenants.py           # GET /api/v1/tenants y /api/v1/tenants/{slug}
│   ├── institutions.py      # Endpoints progresivos de las 7 Dimensiones
│   ├── benchmark.py         # Comparación multi-institución
│   ├── corpus.py            # Constructor facetado, WoS AST, Scopus, PubMed, citas, exports
│   └── topology.py          # Lanzamiento, polling y lectura de jobs SOM y UMAP
└── services/
    ├── institution_service.py # Consultas a inst_*_mv + derivación de ratios (FWCI, Top10, OA%)
    ├── viz_adapter.py         # Wrapper de sos-mcp-services/services/openalex/tools/viz_tools.py -> Plotly JSON
    └── job_worker.py          # Cola asíncrona con semáforos para Pushdown y GPU
```

### 2.2. Contratos de Endpoints (`/api/v1/`)

1. **`tenants.py`:**
   - `GET /api/v1/tenants`: lista tenants activos con su `branding` y `features`.
   - `GET /api/v1/tenants/{slug}`: devuelve la configuración completa del tenant.
2. **`institutions.py`** (todos aceptan `?year_from=2015&year_to=2025`):
   - `GET /api/v1/institutions/{slug}/overview`:
     - Lee `rag.inst_annual_mv` (o `works_flat` filtrado si el tenant es una subdependencia sin ROR propio).
     - Devuelve: `kpis` (documentos, citas, FWCI promedio ponderado, % Top 10%, % Top 1%, H-index si aplica o precalculado, % OA, % Diamante, gasto APC USD, ahorro Diamante USD), `annual_series`, `oa_distribution`, `doc_types`.
   - `GET /api/v1/institutions/{slug}/themes`:
     - Lee `rag.inst_topics_mv`. Devuelve jerarquía `domain -> field -> subfield -> topic` (para Sunburst), índice de concentración de Gini temático y matriz de evolución anual por campo/subcampo.
   - `GET /api/v1/institutions/{slug}/collaboration`:
     - Lee `rag.inst_collab_mv`. Devuelve serie anual de `% Colaboración Internacional`, conteo por código ISO de país (mapa coroplético) y Top socios nacionales e internacionales.
   - `GET /api/v1/institutions/{slug}/sdgs`:
     - Lee `rag.inst_sdg_mv`. Devuelve los 17 ODS con `doc_count`, `cits_sum`, `fwci` y `% Top 10%`.
   - `GET /api/v1/institutions/{slug}/snii-preview`:
     - Lee `snii_padron` en `tlachia_core.db` filtrando por `snii_match_json`. Devuelve distribución real por nivel (Candidato, I, II, III, Emérito), áreas de conocimiento, ranking de subdependencias y `% cobertura ORCID / OpenAlex ID`. Si `show_snii_subdependencies_preview` es `false`, retorna `{ "enabled": false }`.
   - `GET /api/v1/institutions/{slug}/works`:
     - Consulta paginada sobre `rag.works_flat` (`page`, `page_size`, `year`, `sdg_id`, `oa_status`, `doc_type`, `q`).
3. **`benchmark.py`:**
   - `POST /api/v1/benchmark/compare`: recibe `{ "rors": [...], "year_from": 2020, "year_to": 2025 }`. Consulta `rag.inst_annual_mv` / `rag.cube_institutions_yearly` y devuelve tabla comparativa + series temporales alineadas + gráfica Plotly JSON lista.
4. **`corpus.py`:**
   - Expone bajo `/api/v1/corpus/*` y `/api/v1/jobs/*` las capacidades de `tlachia-metrics`:
     - Vista previa de filtros y compilación **WoS AST** (`compile_wos_query`).
     - Búsqueda asistida **Scopus** y **PubMed**.
     - Derivación de corpus citantes y referencias (`citations.py`).
     - Creación de jobs *pushdown* usando `TlachIAMetricsEngine.process_and_export_package`, aplicando la lógica de reutilización de sub-corpus cuando exista un corpus padre en `user_saved_corpus`.
5. **`topology.py`:**
   - `POST /api/v1/topology/som`: recibe `{ "source_type": "package|benchmark", "package_name": "...", "entity": "organizations", "period": "full", "rows": null, "cols": null, "big_som": true }`.
     - Verifica `topology_cache`. Si no existe en caché, encola el job en `job_worker.py` usando `knomap_engine.SOMSolver` (detecta CUDA con `detect_hardware()` y hace fallback automático a CPU si no hay GPU disponible).
     - Persiste matrices de pesos, coordenadas hexagonales, U-Matrix, planos de componentes y clustering Vesanto/Silhouette en `TOPOLOGY_CACHE_DIR`.
   - `POST /api/v1/topology/umap`: recibe `{ "source_type": "package|corpus", "mode": "indicators|semantic", ... }`. Ejecuta `knomap_engine.run_umap` / `semantic_engine` sobre la matriz de indicadores o los textos del corpus acotado (`LIMIT` gobernado) y guarda coordenadas 2D/3D + etiquetas de cluster HDBSCAN en caché.
   - `GET /api/v1/topology/jobs/{job_id}` y `GET /api/v1/topology/result/{cache_key}`: consulta progreso y retorna JSON listo para graficar.

### 2.3. Adaptador Visual (`backend/app/services/viz_adapter.py`)
- Importar/adaptar las funciones de generación de figuras de `sos-mcp-services/services/openalex/tools/viz_tools.py` para extraer el objeto `go.Figure` y serializar `fig.to_plotly_json()`.
- Devolver `{ "data": ..., "layout": ... }` para que `react-plotly.js` en el frontend renderice de forma interactiva sin generar archivos HTML temporales en disco por cada clic.

### 2.4. Gobernanza de Cola (`backend/app/services/job_worker.py`)
- Usar `ThreadPoolExecutor` / `asyncio.Semaphore` respaldado por la tabla `computation_jobs` en `tlachia_core.db`:
  - Semáforo 1 (`MAX_CONCURRENT_PUSHDOWN_JOBS = 2`): protege ClickHouse ante múltiples ejecuciones simultáneas de `ClickHousePushdownEngine`.
  - Semáforo 2 (`MAX_CONCURRENT_GPU_JOBS = 1`): evita colisiones de VRAM (`CUDA OOM`) al entrenar SOM o UMAP en GPU.

**Verificación Fase 2:**
- `pytest` cubriendo endpoints de las 7 Dimensiones, comparación de 3 instituciones, compilación WoS, generación Plotly JSON y ejecución de un job `SOM` de prueba sobre un paquete de muestra con lectura desde caché en la segunda llamada.

---

## 6. Fase 3 — Frontend Unificado (`TlachIA/frontend/`)

**Objetivo:** Construir una única aplicación React + Vite que integre el tablero ejecutivo en 7 Dimensiones Estratégicas, Benchmarking, constructor avanzado de `tlachia-metrics` y visor interactivo SOM/UMAP.

### 3.1. Stack y Navegación Principal
- React 18 + Vite + `axios` + `lucide-react` + `plotly.js-dist-min` + `react-plotly.js`.
- Barra superior unificada (inspirada en `tlachia-metrics/frontend/src/components/SuiteBar/`) con 4 vistas principales:
  1. **Panorama Institucional (7 Dimensiones)** — Ruta por defecto (`/institution/:slug`).
  2. **Benchmarking Comparativo** — Comparación directa entre *N* instituciones/dependencias.
  3. **Constructor de Corpus & Métricas** — Flujo completo de `tlachia-metrics`.
  4. **Copiloto TlachIA** — Enlace contextual hacia `TlachIA-Agentic` (`VITE_LIBRECHAT_URL`) enviando `tenant_slug` / `corpus_id` activo.

### 3.2. Implementación de las 7 Dimensiones (`InstitutionTemplatePage.jsx`)
- **Cabecera Parametrizable:** selector de tenant (`UNAM`, `Fac. Ciencias`, `CINVESTAV`, `UAM`, `USP`), aplicación dinámica de `branding.primary_color` / `accent_color` / logo en variables CSS, badges ROR y OpenAlex ID, y selector temporal global (`Histórico`, `Últimos 5 años`, `Últimos 10 años`, `Personalizado`).
- **Barra Sticky de Navegación por Dimensiones:** *Magnitud · Trayectoria · Conocimiento · Colaboración · Sostenibilidad · Claustro SNII · Evidencia*.
- **Carga progresiva (`useInstitutionSection.js`):** cada dimensión dispara su endpoint `/api/v1/institutions/{slug}/*` solo al entrar en viewport (usando `IntersectionObserver`) o al cambiar el filtro temporal.
  - **Dimensión 1 (`Dim1MagnitudeImpact.jsx`):** 5 KPIs Hero arriba del pliegue + bloque 2 columnas (Tiers T1–T4, Top 1%, Percentil, Velocidad de citación) con tooltips metodológicos (`?`).
  - **Dimensión 2 (`Dim2TrajectoryPublishing.jsx`):** Gráfico Plotly dual sincronizado (Documentos vs FWCI anual) + 3 columnas (evolución OA apilada 6 vías, Donut OA + **Gasto APC USD / Ahorro Diamante**, tipos de documentos) + botón *"Abrir comparación contra pares"*.
  - **Dimensión 3 (`Dim3KnowledgeStructure.jsx`):** Gini + Sunburst interactivo 4 niveles + evolución temática + botón bajo demanda **"Explorar Topología SOM / UMAP"** (abre panel/drawer de `TopologyExplorer.jsx` conectado a `/api/v1/topology/*`).
  - **Dimensión 4 (`Dim4CollaborationNetwork.jsx`):** Mapa coroplético Plotly + tendencia anual `% Colaboración Internacional` + tablas Top socios nacionales y extranjeros.
  - **Dimensión 5 (`Dim5SustainabilitySDGs.jsx`):** Matriz interactiva de 17 ODS; hacer clic en un ODS filtra automáticamente la tabla documental de la Dimensión 7 y desplaza al usuario con scroll suave.
  - **Dimensión 6 (`Dim6SniiSubdepsPreview.jsx`):** Renderizado condicional según `features.show_snii_subdependencies_preview`; muestra barras reales por nivel SNII, áreas y treemap de subdependencias con `% cobertura ORCID / OpenAlex` + nota metodológica explícita.
  - **Dimensión 7 (`Dim7EvidenceAndAI.jsx`):** Botón *"Profundizar en Copiloto TlachIA (LibreChat)"* + tabla paginada de publicaciones filtrable por año, ODS, OA y búsqueda libre con enlaces a DOI y OpenAlex.

### 3.3. Integración del Constructor Avanzado y Visor SOM/UMAP
- Portar y adaptar a `/api/v1/corpus/*` los componentes de `tlachia-metrics/frontend/src/components/`: `ScopusControls.jsx`, `PubmedControls.jsx`, `MetricsConfigTab.jsx`, `TablePreviewTab.jsx`, `CitingWorksModal.jsx`, `CorpusManagerModal.jsx`.
- Crear `TopologyExplorer.jsx`:
  - Pestaña **SOM**: selector de plano de componente (cualquier indicador), U-Matrix 2D/3D, coloreado por cluster Vesanto, tabla de entidades por neurona/cluster.
  - Pestaña **UMAP**: scatter interactivo 2D/3D coloreado por cluster HDBSCAN o campo/subcampo, con inspección de puntos al hover/clic.

### 3.4. Arquitectura de Modo Portal Institucional Dedicado / Transferible (`PORTAL_MODE`)

Para permitir que el **Panorama Institucional** pueda entregarse y hospedarse como un portal independiente de una institución (p. ej. portal oficial de la UNAM bajo dominio `.unam.mx`), el backend y el frontend deben respetar tres reglas estructurales:

1. **Desacoplamiento del módulo `src/modules/panorama/`:**
   - Los componentes `Dim1..Dim7` e `InstitutionTemplatePage.jsx` no deben importar directamente módulos pesados del Constructor de Corpus (`ScopusControls`, `MetricsConfigTab`).
   - Todo acceso desde el Panorama hacia herramientas avanzadas (*"Construir corpus"*, *"Explorar Topología SOM/UMAP"*, *"Abrir Copiloto"*) debe estar condicionado por banderas declarativas en `tenant_config.features` (`enable_corpus_builder`, `enable_topology`, `enable_copilot`, `enable_benchmarking`).
2. **Bloqueo opcional de Tenant (`PORTAL_MODE` y `LOCKED_TENANT_SLUG`):**
   - En `PORTAL_MODE=suite` (por defecto), se muestra la navegación completa de la suite y el selector global de instituciones.
   - En `PORTAL_MODE=institutional` con `LOCKED_TENANT_SLUG=unam` (`VITE_PORTAL_MODE=institutional`, `VITE_DEFAULT_TENANT=unam`), la ruta raíz `/` abre directamente el Panorama de esa institución (permitiendo navegar únicamente entre la entidad matriz y sus subdependencias autorizadas), ocultando rutas de administración multi-tenant o módulos deshabilitados, y aplicando en el backend el filtro de seguridad correspondiente sobre `/api/v1/tenants` y `/api/v1/institutions/*`.
3. **Abstracción de proveedor de datos en `services/institution_service.py`:**
   - Ningún router HTTP de `institutions.py` debe contener SQL directo de ClickHouse; todas las lecturas de las 7 Dimensiones pasan por `institution_service.py`.
   - Esto permite dos esquemas de entrega institucional sin tocar el frontend ni los contratos REST: **(a)** portal web en servidor institucional consumiendo las vistas `inst_*_mv` del clúster central, o **(b)** **entrega autónoma (*Standalone Edition*)** leyendo de un paquete recortado local (tablas agregadas + obras de la institución en Parquet/DuckDB o ClickHouse ligero de pocos GB) operable en una máquina virtual estándar.

**Verificación Fase 3:**
- Build limpio (`npm run build`) validado tanto en `VITE_PORTAL_MODE=suite` como en `VITE_PORTAL_MODE=institutional` (`VITE_DEFAULT_TENANT=unam`), navegación fluida entre los 5 tenants semilla, carga de Dimensión 1–2 sin esperar por Dimensión 4–7, interacción de filtro ODS → Dimensión 7, y renderizado en vivo de un mapa SOM/UMAP.

---

## 7. Fase 4 — Integración de `sos-mcp-services` y `TlachIA-Agentic`

**Objetivo:** Conectar el copiloto conversacional (`LibreChat`) al mismo motor ClickHouse y `tlachia-metrics` que usa el portal web, eliminando dependencias de scripts locales o SQL sin gobernanza.

### 4.1. Actualizaciones en `sos-mcp-services`
1. **Generalización global en `services/openalex/tools/`:**
   - Añadir herramientas globales que consulten `rag.works_flat` y `rag.cube_*` sin restringir por país México (manteniendo las funciones de `mexico_tools.py` para compatibilidad).
2. **Nuevo microservicio `services/tlachiametrics/mcp_server.py` (puerto `8018`):**
   - Exponer herramientas FastMCP sobre `TlachIAMetricsEngine`:
     - `tlachia_run_corpus_metrics(filters_or_wos_query, package_name, entities, year_from, year_to)`
     - `tlachia_get_summary_table(package_name, entity, period, top_n)`
     - `tlachia_benchmark_institutions(ror_ids, year_from, year_to)`
   - Conectar al mismo almacenamiento `EXPORTS_DIR` / `TOPOLOGY_CACHE_DIR` definido en `.env` para que un corpus generado desde LibreChat pueda abrirse luego en el portal web y viceversa.
3. **Aislamiento de reportes en `services/openalex/mcp_server.py`:**
   - Cambiar la ruta pública `/reports/{filename}` a `/reports/{session_or_user_id}/{filename}` validando prefijo y permisos básicos de sesión.
4. **Limpieza de `services/knomap/mcp_server.py`:**
   - Reemplazar rutas hardcodeadas `KNOMAP_CANDIDATES` usando `import knomap_engine` (instalado en modo editable desde `../knomap`).

### 4.2. Configuración de `TlachIA-Agentic` (`librechat.yaml` y Compose)
1. **Portabilidad en `librechat-compose.yml` y soporte para Túnel SSH:**
   - Reemplazar el bind mount absoluto `/mnt/expansion/desplegados/sos-mcp-services/.agents/skills/openalex-mexico-clickhouse` (línea 57) por ruta relativa/variable (`${SOS_SKILLS_MOUNT:-../sos-mcp-services/.agents/skills/openalex-mexico-clickhouse}`).
   - Documentar conectividad desde Docker vía túnel SSH (`host.docker.internal:8002/mcp` o `host.docker.internal:18124`, detallado en [ENTORNO_RAMIRO_Y_RUTAS.md](ENTORNO_RAMIRO_Y_RUTAS.md)).
2. **Registrar `sos_tlachiametrics`** en `mcpServers` y `defaultPinnedTools` dentro de `TlachIA-Agentic/librechat.yaml`.
3. **Asegurar `clickhouse-mcp`** (`clickhouse-mcp-compose.yml`):
   - Configurar un usuario ClickHouse de solo lectura (`readonly=1`, `max_execution_time=30`, `max_memory_usage=4294967296`) para consultas exploratorias del agente, y dirigir los cálculos agregados pesados al nuevo `sos_tlachiametrics`.
4. **Configuración dual de LLM en `librechat.yaml`:**
   - Mantener listos los perfiles de **C3 UNAM (`gpt-oss-120b`)** y **Google Gemini** (`GEMINI_API_KEY`) con Langfuse activado para auditar consumo de tokens, latencia y llamadas a herramientas MCP.
5. **Enlace bidireccional con el Portal Web:**
   - Permitir abrir LibreChat desde la Dimensión 7 o desde `TablePreviewTab` pre-cargando un prompt contextual con el `tenant_slug` o `package_name` activo.

**Verificación Fase 4:**
- Desde LibreChat, solicitar un estudio comparativo entre UNAM y CINVESTAV usando `gpt-oss-120b` o Gemini: confirmar en los logs de Langfuse que el agente invoca `sos_tlachiametrics` / `sos_openalex` / `sos_knomap` contra ClickHouse (sin usar la API pública gratuita de OpenAlex) y renderiza artefactos Plotly en el panel lateral.

---

## 8. Fase 5 — Pruebas Integrales y Validación Final (`TlachIA/tests/`)

1. **Suite de paridad matemática (`tests/test_parity.py`):**
   - Contrastar para al menos 2 instituciones (`unam`, `uam`) que los KPIs de `GET /api/v1/institutions/{slug}/overview` coincidan con los calculados por `TlachIAMetricsEngine` sobre el mismo conjunto de publicaciones.
2. **Suite de resiliencia y concurrencia (`tests/test_concurrency.py`):**
   - Disparar 4 peticiones simultáneas a `/api/v1/topology/som` y `/api/v1/corpus/jobs` comprobando que `job_worker.py` encola correctamente respetando los límites (`max 2 pushdown`, `max 1 GPU`) sin `MEMORY_LIMIT_EXCEEDED` ni `CUDA OOM`.
3. **Pruebas End-to-End (`tests/e2e/` con Playwright):**
   - Flujo 1: Carga de `unam` → verificación visual de Dimensiones 1–6 → clic en ODS 13 → filtrado en Dimensión 7.
   - Flujo 2: Cambio a `usp` → verificación de que la Dimensión 6 (SNII) se oculta automáticamente.
   - Flujo 3: Apertura bajo demanda de SOM/UMAP en Dimensión 3.
   - Flujo 4: Consulta en LibreChat (`TlachIA-Agentic`) generando un artefacto visual y traza en Langfuse.

---

## 9. Orden de Ejecución Sugerido para el Implementador

1. **Bloque 1 (Datos):** Ejecutar Fase 1 (`sql/init_core_db.py`, `sql/materialized_views.sql`, `sql/populate_inst_mvs.py`, `sql/seed_tenants_and_snii.py`) y validar tiempos en ClickHouse.
2. **Bloque 2 (API & Motores):** Construir Fase 2 (`backend/app/routers/*`, `viz_adapter.py`, `job_worker.py`) y pasar `pytest` de paridad y caché SOM/UMAP.
3. **Bloque 3 (Frontend):** Construir Fase 3 (`InstitutionTemplatePage.jsx`, `Dim1..Dim7`, `TopologyExplorer.jsx`, integración de componentes `tlachia-metrics`).
4. **Bloque 4 (MCP & LibreChat):** Completar Fase 4 (`sos_tlachiametrics`, ajustes en `sos-mcp-services` y `librechat.yaml`) y cerrar con la Fase 5 (Playwright E2E).
