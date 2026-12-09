import React from 'react'

const LEVEL_LABELS = {
  C: 'Candidato',
  '1': 'Nivel I',
  '2': 'Nivel II',
  '3': 'Nivel III',
  E: 'Emérito',
}

export function Dim6SniiSubdepsPreview({ sectionRef, data, loading, error, enabled }) {
  if (!enabled) return null

  return (
    <section id="dim-6" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 6 · Radiografía del Claustro SNII</span>
          <h2 className="dim-title">Distribución real del padrón SNII y cobertura de identificadores</h2>
          <p className="dim-subtitle">
            {data?.methodology_note ||
              'Conteos exactos del padrón oficial SNII y cobertura de ORCID / OpenAlex por subdependencia.'}
          </p>
        </div>
      </div>

      {loading && <div className="alert-box">Cargando desglose del padrón SNII...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && data.enabled === false && (
        <div className="alert-box">Bloque SNII deshabilitado para esta institución.</div>
      )}

      {data && data.enabled && (
        <>
          <div className="kpi-grid-5" style={{ marginBottom: '1rem' }}>
            <div className="kpi-card">
              <div className="kpi-label">Investigadores SNII</div>
              <div className="kpi-value" style={{ fontSize: '1.5rem' }}>
                {Number(data.total_researchers || 0).toLocaleString('es-MX')}
              </div>
              <div className="kpi-foot">Padrón oficial cargado</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Cobertura ORCID</div>
              <div className="kpi-value" style={{ fontSize: '1.5rem' }}>{data.orcid_coverage_pct}%</div>
              <div className="kpi-foot">Identificador persistente</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Cobertura OpenAlex</div>
              <div className="kpi-value" style={{ fontSize: '1.5rem' }}>{data.openalex_coverage_pct}%</div>
              <div className="kpi-foot">Perfil bibliométrico enlazado</div>
            </div>
          </div>

          <div className="grid-2">
            <div className="subcard">
              <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Niveles SNII</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Nivel</th>
                    <th>Investigadores</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(data.levels || {}).map(([lvl, cnt]) => (
                    <tr key={lvl}>
                      <td><strong>{LEVEL_LABELS[lvl] || lvl}</strong></td>
                      <td>{Number(cnt).toLocaleString('es-MX')}</td>
                    </tr>
                  ))}
                  {Object.keys(data.levels || {}).length === 0 && (
                    <tr>
                      <td colSpan={2} style={{ color: 'var(--text-muted)' }}>
                        Aún no hay registros SNII cargados en tlachia_core.db.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="subcard">
              <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Subdependencias Declaradas</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Subdependencia</th>
                    <th>SNII</th>
                    <th>% ORCID</th>
                    <th>% OpenAlex</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.subdependencies || []).slice(0, 10).map((sub) => (
                    <tr key={sub.name}>
                      <td>{sub.name}</td>
                      <td>{sub.count}</td>
                      <td>{sub.orcid_coverage_pct}%</td>
                      <td>{sub.openalex_coverage_pct}%</td>
                    </tr>
                  ))}
                  {(data.subdependencies || []).length === 0 && (
                    <tr>
                      <td colSpan={4} style={{ color: 'var(--text-muted)' }}>
                        Importa el padrón oficial con sql/seed_tenants_and_snii.py --snii-file.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
