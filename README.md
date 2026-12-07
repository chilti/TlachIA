# TlachIA — Plataforma Unificada de Inteligencia Cienciométrica y Ciencia Abierta

## Objetivo del Proyecto

**TlachIA** es una plataforma integral de inteligencia científica y ciencia abierta diseñada para apoyar la toma de decisiones estratégicas en universidades, centros de investigación, consorcios académicos y organismos de ciencia y tecnología.

Permite evaluar el desempeño, el impacto internacional, las redes de colaboración y el retorno económico de las políticas de publicación —cuantificando con precisión el gasto en cargos por procesamiento de artículos (APC) y el ahorro generado por el acceso abierto diamante—, combinando tableros ejecutivos de lectura inmediata, análisis comparativos frente a instituciones pares, cartografía avanzada de frentes de conocimiento y un asistente de inteligencia artificial auditado que genera diagnósticos y reportes con cifras verificables.

---

## Funcionalidades Principales

1. **Tablero Institucional Parametrizable (7 Dimensiones Estratégicas)**
   - Vista ejecutiva adaptable por universidad, facultad o centro de investigación (vía ROR / OpenAlex ID) con carga progresiva de alta velocidad mediante vistas materializadas en ClickHouse:
     - **Dimensión 1 — Magnitud e Impacto Global:** indicadores clave de producción, citación, impacto normalizado (**FWCI**), percentiles, excelencia (**Top 10% / Top 1%**), índice H y velocidad de citación.
     - **Dimensión 2 — Trayectoria y Economía de Publicación:** evolución histórica, distribución en las **6 vías de Acceso Abierto** (Diamante, Gold, Híbrido, Verde, Bronce, Cerrado), **gasto estimado en APC (USD)** y **ahorro generado por Acceso Abierto Diamante**.
     - **Dimensión 3 — Estructura y Especialización del Conocimiento:** perfil temático (índice de concentración de Gini, taxonomía jerárquica de 4 niveles y evolución por campos/tópicos).
     - **Dimensión 4 — Redes de Colaboración Científica:** mapa geográfico de países colaboradores, tendencia de internacionalización y ranking de socios institucionales nacionales y extranjeros.
     - **Dimensión 5 — Incidencia Social y Agenda 2030:** matriz interactiva alineada con los **17 Objetivos de Desarrollo Sostenible (ODS)** vinculada directamente con el respaldo documental.
     - **Dimensión 6 — Radiografía del Claustro SNII y Dependencias:** distribución real por niveles y áreas del padrón SNII, cobertura de identificadores persistentes (ORCID / OpenAlex) y desagregación preliminar por facultades o institutos.
     - **Dimensión 7 — Evidencia Documental y Síntesis Ejecutiva:** explorador paginado y filtrable de publicaciones con enlace directo a DOI/OpenAlex y acceso contextual al copiloto de IA.

2. **Benchmarking Comparativo entre Instituciones**
   - Contraste directo entre múltiples universidades, institutos o dependencias pares en indicadores de producción, impacto normalizado, acceso abierto, colaboración y costos APC.

3. **Constructor Avanzado de Corpus y Motor de Indicadores (`tlachia-metrics`)**
   - Conformación de corpus personalizados mediante filtros facetados, listas de DOIs/IDs, **compilador de sintaxis Web of Science (AST)**, conectores a **Scopus** y **PubMed**, y derivación de artículos citantes y referencias.
   - Cálculo *pushdown* en ClickHouse de **32+ indicadores** desagregados en **17 entidades analíticas** y exportación en **Excel estilizado, CSV, Parquet y `.zip`**.

4. **Modelado Topológico y Semántico (`knomap` + `Topics`)**
   - Entrenamiento bajo demanda (GPU CUDA con respaldo en CPU) de **Mapas Autoorganizados de Kohonen (SOM)** con visualización de U-Matrix 2D/3D, planos de componentes por indicador y clustering.
   - Proyecciones **UMAP** (sobre indicadores o embeddings semánticos), estimación de dimensión intrínseca y detección de frentes de investigación.

5. **Copiloto Cienciométrico Agéntico (`TlachIA-Agentic` / LibreChat + MCPs)**
   - Asistente conversacional multi-modelo (C3 `gpt-oss-120b` y Google Gemini, con trazabilidad en Langfuse) que consulta ClickHouse y los motores de `tlachia-metrics`, `knomap` y `sos-mcp-services` vía **MCP**, generando gráficas interactivas Plotly/PyVis y borradores de informes técnicos y *policy briefs* con cifras verificadas.

---

## Arquitectura Técnica y Proyectos Integrados

- **Motores de datos consolidados (2):** **ClickHouse** como fuente única analítica (cubos `SummingMergeTree`, vistas materializadas por institución y tabla plana `works_flat` sin `JOIN`s relacionales) + **SQLite** (`tlachia_core.db`, migrable a PostgreSQL) para configuración de instituciones/tenants, padrón SNII, usuarios y cola de trabajos.
- **Repositorios conectados:** `sinapsisai` (`tlachia_unam`), `tlachia-metrics` (`openalex_indicators_engine`), `knomap` (`knomap_engine`), `sos-mcp-services` y `TlachIA-Agentic`.

---

## Instalación Rápida (Fase 0 — Entorno de Desarrollo)

Ejecutar dentro de un entorno virtual Python (`>= 3.10`) desde la raíz `TlachIA/`:

```bash
# 1. Instalar motores compartidos en modo editable (sin duplicar código)
pip install -e ../tlachia-metrics --no-build-isolation --no-deps
pip install -e ../knomap --no-build-isolation --no-deps
pip install -e ./backend --no-build-isolation --no-deps

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env con credenciales ClickHouse, ORCID y LLM (ver guía de túnel SSH si trabajas fuera del C3)

# 3. Verificar Fase 0 (imports editables y health endpoint)
python tests/test_phase0_imports.py

# 4. Levantar esqueleto FastAPI
uvicorn app.main:app --app-dir backend --reload --port 8000
```

## Documentación Técnica

- Plan detallado de implementación (Fases 0 a 5): [docs/PLAN_IMPLEMENTACION_DETALLADO.md](docs/PLAN_IMPLEMENTACION_DETALLADO.md)
- Entorno local con túnel SSH y auditoría de rutas entre repositorios: [docs/ENTORNO_RAMIRO_Y_RUTAS.md](docs/ENTORNO_RAMIRO_Y_RUTAS.md)
- Análisis del marco VIT^L, iniciativas internacionales y convergencia con el Reglamento Interior de la SECIHTI: [docs/ANALISIS_VITAL_E_INICIATIVAS.md](docs/ANALISIS_VITAL_E_INICIATIVAS.md)
