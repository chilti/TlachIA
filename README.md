# TlachIA — Prototipo Unificado de Inteligencia Cienciométrica

Repositorio integrador que ensambla en una sola plataforma de software los cinco proyectos base del ecosistema:

- **`sinapsisai` (`tlachia_unam`)**: Diseño de plantilla institucional parametrizable en 7 Actos y consolidación a 2 motores (ClickHouse + SQLite).
- **`tlachia-metrics`**: Motor de cálculo *pushdown* en ClickHouse (`openalex_indicators_engine`), cubos estáticos, compilador WoS AST, conectores Scopus/PubMed y exportadores Excel/Parquet/ZIP.
- **`knomap`**: Motor topológico SOM (`SOMSolver` en PyTorch CUDA / CPU), UMAP y modelado de variedades semánticas (`knomap_engine`).
- **`sos-mcp-services`**: Microservicios FastMCP, generadores visuales Plotly/PyVis (`viz_tools.py`), frentes de investigación (`services/topics`) y biblioteca de *skills*.
- **`TlachIA-Agentic`**: Interfaz conversacional LibreChat + observabilidad Langfuse + ClickHouse MCP + configuración multi-LLM (`gpt-oss-120b` / Google Gemini).

---

## Instalación rápida (Fase 0 — Entorno de Desarrollo)

Se recomienda ejecutar dentro de un entorno virtual Python (`>= 3.10`) desde la raíz `TlachIA/`:

```bash
# 1. Instalar motores compartidos en modo editable (sin duplicar código)
pip install -e ../tlachia-metrics --no-build-isolation --no-deps
pip install -e ../knomap --no-build-isolation --no-deps
pip install -e ./backend --no-build-isolation --no-deps

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env con credenciales ClickHouse, ORCID y LLM

# 3. Verificar Fase 0 (imports editables y health endpoint)
python tests/test_phase0_imports.py

# 4. Levantar esqueleto FastAPI
uvicorn app.main:app --app-dir backend --reload --port 8000
```

## Documentación Técnica

- Plan detallado de implementación (Fases 0 a 5): [docs/PLAN_IMPLEMENTACION_DETALLADO.md](docs/PLAN_IMPLEMENTACION_DETALLADO.md)
- Entorno local con túnel SSH y auditoría de rutas entre repositorios: [docs/ENTORNO_RAMIRO_Y_RUTAS.md](docs/ENTORNO_RAMIRO_Y_RUTAS.md)
