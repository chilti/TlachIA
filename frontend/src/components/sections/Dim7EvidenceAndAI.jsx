import React from 'react'
import { Bot, ExternalLink, Search } from 'lucide-react'
import { buildCopilotUrl } from '../../config/portalConfig'

export function Dim7EvidenceAndAI({
  sectionRef,
  tenant,
  data,
  loading,
  error,
  filters,
  onFilterChange,
  onPageChange,
}) {
  const enableCopilot = tenant?.features?.enable_copilot !== false
  const totalPages = Math.max(1, Math.ceil((data?.total || 0) / (filters.page_size || 20)))

  return (
    <section id="dim-7" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 7 · Evidencia Documental y Copiloto IA</span>
          <h2 className="dim-title">¿Qué publicaciones respaldan estas cifras?</h2>
          <p className="dim-subtitle">
            Explorador paginado directamente sobre ClickHouse con acceso directo a DOI y OpenAlex.
          </p>
        </div>

        {enableCopilot && (
          <a
            className="btn btn-accent"
            href={buildCopilotUrl({ tenantSlug: tenant?.slug })}
            target="_blank"
            rel="noreferrer"
          >
            <Bot size={16} />
            Profundizar en Copiloto TlachIA
          </a>
        )}
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.65rem', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', flex: '1 1 240px' }}>
          <Search size={16} color="#64748b" />
          <input
            className="input"
            style={{ width: '100%' }}
            placeholder="Buscar por título o DOI..."
            value={filters.q || ''}
            onChange={(e) => onFilterChange({ q: e.target.value, page: 1 })}
          />
        </div>

        <select
          className="select"
          value={filters.oa_status || ''}
          onChange={(e) => onFilterChange({ oa_status: e.target.value || null, page: 1 })}
        >
          <option value="">Todas las vías OA</option>
          <option value="diamond">Diamante</option>
          <option value="gold">Gold</option>
          <option value="hybrid">Hybrid</option>
          <option value="green">Green</option>
          <option value="bronze">Bronze</option>
          <option value="closed">Closed</option>
        </select>

        {filters.sdg_id && (
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => onFilterChange({ sdg_id: null, page: 1 })}
          >
            ODS {filters.sdg_id} ×
          </button>
        )}
      </div>

      {loading && <div className="alert-box">Consultando publicaciones...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && (
        <>
          <div style={{ overflowX: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Año</th>
                  <th>Título</th>
                  <th>Tipo</th>
                  <th>OA</th>
                  <th>Citas</th>
                  <th>FWCI</th>
                  <th>Enlaces</th>
                </tr>
              </thead>
              <tbody>
                {(data.items || []).map((w) => (
                  <tr key={w.id}>
                    <td>{w.publication_year}</td>
                    <td><strong>{w.title || '(Sin título)'}</strong></td>
                    <td>{w.type}</td>
                    <td>{w.oa_status}</td>
                    <td>{Number(w.cited_by_count || 0).toLocaleString('es-MX')}</td>
                    <td>{w.fwci}</td>
                    <td style={{ whiteSpace: 'nowrap' }}>
                      {w.doi && (
                        <a href={w.doi} target="_blank" rel="noreferrer" style={{ marginRight: 8 }}>
                          DOI <ExternalLink size={12} />
                        </a>
                      )}
                      {w.id && (
                        <a href={w.id} target="_blank" rel="noreferrer">
                          OpenAlex <ExternalLink size={12} />
                        </a>
                      )}
                    </td>
                  </tr>
                ))}
                {(data.items || []).length === 0 && (
                  <tr>
                    <td colSpan={7} style={{ color: 'var(--text-muted)' }}>
                      No se encontraron publicaciones para los filtros actuales.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              marginTop: '1rem',
              fontSize: '0.85rem',
            }}
          >
            <span>
              Total: {Number(data.total || 0).toLocaleString('es-MX')} · Página {data.page} de {totalPages}
            </span>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={data.page <= 1}
                onClick={() => onPageChange(data.page - 1)}
              >
                Anterior
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={data.page >= totalPages}
                onClick={() => onPageChange(data.page + 1)}
              >
                Siguiente
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
