import React, { useMemo } from 'react'
import { PlotlyChart } from '../common/PlotlyChart'

export function Dim4CollaborationNetwork({ sectionRef, data, loading, error }) {
  const mapFigure = useMemo(() => {
    const countries = data?.countries || []
    if (!countries.length) return null
    return {
      data: [
        {
          type: 'choropleth',
          locationmode: 'ISO-3',
          locations: countries.map((c) => c.code),
          z: countries.map((c) => c.doc_count),
          text: countries.map((c) => `${c.code}: ${c.doc_count} docs (FWCI ${c.fwci_avg})`),
          colorscale: 'Blues',
          colorbar: { title: 'Coautorías' },
        },
      ],
      layout: {
        title: 'Mapa de Países Colaboradores',
        geo: { projection: { type: 'natural earth' } },
        margin: { l: 0, r: 0, t: 40, b: 0 },
      },
    }
  }, [data])

  return (
    <section id="dim-4" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 4 · Redes de Colaboración</span>
          <h2 className="dim-title">¿Con quién construimos el conocimiento?</h2>
          <p className="dim-subtitle">
            Países e instituciones socias calculados directamente sobre coautorías en ClickHouse.
          </p>
        </div>
      </div>

      {loading && <div className="alert-box">Cargando redes de colaboración...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && (
        <div className="grid-2">
          <div className="subcard">
            {mapFigure ? (
              <PlotlyChart figure={mapFigure} style={{ width: '100%', height: '330px' }} />
            ) : (
              <div className="alert-box">Sin datos geográficos de colaboración.</div>
            )}
          </div>

          <div className="subcard">
            <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Top Países e Instituciones Socias</h3>
            <div className="grid-2">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>País</th>
                    <th>Docs</th>
                    <th>FWCI</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.countries || []).slice(0, 8).map((c) => (
                    <tr key={c.code}>
                      <td><strong>{c.code}</strong></td>
                      <td>{Number(c.doc_count).toLocaleString('es-MX')}</td>
                      <td>{c.fwci_avg}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <table className="data-table">
                <thead>
                  <tr>
                    <th>Institución ROR</th>
                    <th>Docs</th>
                    <th>FWCI</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.institutions || []).slice(0, 8).map((inst) => (
                    <tr key={inst.code}>
                      <td title={inst.code}>{inst.code.replace('https://ror.org/', 'ror:')}</td>
                      <td>{Number(inst.doc_count).toLocaleString('es-MX')}</td>
                      <td>{inst.fwci_avg}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
