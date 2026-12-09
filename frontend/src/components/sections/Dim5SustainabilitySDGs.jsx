import React from 'react'

export function Dim5SustainabilitySDGs({
  sectionRef,
  data,
  loading,
  error,
  selectedSdg,
  onSelectSdg,
}) {
  return (
    <section id="dim-5" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 5 · Incidencia Social y Agenda 2030</span>
          <h2 className="dim-title">¿A qué retos globales responde esta investigación?</h2>
          <p className="dim-subtitle">
            Haz clic en cualquier Objetivo de Desarrollo Sostenible para filtrar la evidencia documental en la Dimensión 7.
          </p>
        </div>

        {selectedSdg && (
          <button type="button" className="btn btn-secondary" onClick={() => onSelectSdg(null)}>
            Limpiar filtro ODS {selectedSdg}
          </button>
        )}
      </div>

      {loading && <div className="alert-box">Cargando matriz ODS 1–17...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && (
        <div className="sdg-grid">
          {(data.sdgs || []).map((sdg) => {
            const active = selectedSdg === sdg.sdg_id
            return (
              <button
                key={sdg.sdg_id}
                type="button"
                className={`sdg-tile ${active ? 'selected' : ''}`}
                onClick={() => onSelectSdg(active ? null : sdg.sdg_id)}
              >
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--tenant-primary)' }}>
                  ODS {sdg.sdg_id}
                </div>
                <div style={{ fontWeight: 600, fontSize: '0.86rem', margin: '0.2rem 0' }}>
                  {sdg.name.replace(/^SDG \d+:\s*/, '')}
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                  {Number(sdg.doc_count).toLocaleString('es-MX')} docs · FWCI {sdg.fwci_avg}
                </div>
              </button>
            )
          })}
        </div>
      )}
    </section>
  )
}
