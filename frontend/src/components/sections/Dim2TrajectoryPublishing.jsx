import React from 'react'
import { BarChart3 } from 'lucide-react'
import { PlotlyChart } from '../common/PlotlyChart'

const fmtUsd = (n) => `$${Number(n || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })} USD`

export function Dim2TrajectoryPublishing({
  sectionRef,
  data,
  loading,
  error,
  enableBenchmarking,
  onOpenBenchmark,
}) {
  const k = data?.kpis || {}

  return (
    <section id="dim-2" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 2 · Trayectoria Histórica y Economía Editorial</span>
          <h2 className="dim-title">¿Cómo hemos evolucionado y bajo qué modelo publicamos?</h2>
          <p className="dim-subtitle">
            Serie cronológica sincronizada frente a FWCI, distribución en las 6 vías de Acceso Abierto y balance APC vs. Diamante.
          </p>
        </div>

        {enableBenchmarking && (
          <button type="button" className="btn btn-secondary" onClick={onOpenBenchmark}>
            <BarChart3 size={16} />
            Abrir comparación contra pares
          </button>
        )}
      </div>

      {loading && <div className="alert-box">Cargando trayectoria y economía de publicación...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && (
        <>
          <div className="subcard" style={{ marginBottom: '1.25rem' }}>
            <PlotlyChart figure={data.charts?.timeseries} style={{ width: '100%', height: '350px' }} />
          </div>

          <div className="grid-3">
            <div className="subcard">
              <PlotlyChart figure={data.charts?.oa_donut} style={{ width: '100%', height: '270px' }} />
            </div>

            <div className="subcard">
              <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Economía de APC y Ahorro Diamante</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem', marginTop: '0.75rem' }}>
                <div className="kpi-card">
                  <div className="kpi-label">Gasto estimado en APC</div>
                  <div className="kpi-value" style={{ fontSize: '1.35rem' }}>
                    {fmtUsd(k.estimated_apc_paid_usd)}
                  </div>
                  <div className="kpi-foot">
                    {k.pct_docs_with_apc}% con APC · Promedio {fmtUsd(k.avg_apc_per_doc_usd)}/doc
                  </div>
                </div>
                <div className="kpi-card">
                  <div className="kpi-label">Ahorro Acceso Abierto Diamante</div>
                  <div className="kpi-value" style={{ fontSize: '1.35rem', color: '#047857' }}>
                    {fmtUsd(k.estimated_diamond_savings_usd)}
                  </div>
                  <div className="kpi-foot">
                    {k.pct_oa_diamond}% en revistas Diamante ($0 APC, ref. $1,800/doc)
                  </div>
                </div>
              </div>
            </div>

            <div className="subcard">
              <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Tipos de Documentos</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Tipo</th>
                    <th>Documentos</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.doc_types || []).slice(0, 7).map((row) => (
                    <tr key={row.doc_type}>
                      <td>{row.doc_type}</td>
                      <td>{Number(row.doc_count).toLocaleString('es-MX')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
