import React, { useState } from 'react'
import { BarChart3 } from 'lucide-react'
import { compareInstitutions } from '../../api/client'
import { PlotlyChart } from '../../components/common/PlotlyChart'

export function BenchmarkPage({ tenants }) {
  const uniqueRors = Array.from(
    new Map(tenants.map((t) => [t.ror_id, t])).values()
  )
  const [selectedRors, setSelectedRors] = useState(
    uniqueRors.slice(0, 3).map((t) => t.ror_id)
  )
  const [yearFrom, setYearFrom] = useState(2020)
  const [yearTo, setYearTo] = useState(2025)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const toggleRor = (ror) => {
    setSelectedRors((prev) =>
      prev.includes(ror) ? prev.filter((item) => item !== ror) : [...prev, ror]
    )
  }

  const runCompare = async () => {
    if (!selectedRors.length) return
    setLoading(true)
    setError(null)
    try {
      const data = await compareInstitutions({
        rors: selectedRors,
        year_from: yearFrom,
        year_to: yearTo,
      })
      setResult(data)
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Error comparando instituciones')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Benchmarking Comparativo</span>
          <h2 className="dim-title">Contraste directo entre instituciones pares</h2>
          <p className="dim-subtitle">
            Compara volumen, FWCI, excelencia Top 10%, Acceso Abierto Diamante y gasto APC en un mismo periodo.
          </p>
        </div>
        <button type="button" className="btn btn-primary" disabled={loading || !selectedRors.length} onClick={runCompare}>
          <BarChart3 size={16} />
          {loading ? 'Comparando...' : 'Ejecutar comparación'}
        </button>
      </div>

      <div className="subcard" style={{ marginBottom: '1.25rem' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.65rem', marginBottom: '1rem' }}>
          {uniqueRors.map((t) => {
            const active = selectedRors.includes(t.ror_id)
            return (
              <button
                key={t.ror_id}
                type="button"
                className={`sticky-pill ${active ? 'active' : ''}`}
                style={
                  active
                    ? { background: 'var(--tenant-primary)', color: '#fff', borderColor: 'var(--tenant-primary)' }
                    : undefined
                }
                onClick={() => toggleRor(t.ror_id)}
              >
                {t.short_name}
              </button>
            )
          })}
        </div>

        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          <label style={{ fontSize: '0.85rem' }}>Desde:</label>
          <input
            type="number"
            className="input"
            style={{ width: 95 }}
            value={yearFrom}
            onChange={(e) => setYearFrom(Number(e.target.value) || 2020)}
          />
          <label style={{ fontSize: '0.85rem' }}>Hasta:</label>
          <input
            type="number"
            className="input"
            style={{ width: 95 }}
            value={yearTo}
            onChange={(e) => setYearTo(Number(e.target.value) || 2025)}
          />
        </div>
      </div>

      {error && <div className="alert-box alert-error">{error}</div>}

      {result && (
        <>
          {result.chart && (
            <div className="subcard" style={{ marginBottom: '1.25rem' }}>
              <PlotlyChart figure={result.chart} style={{ width: '100%', height: '360px' }} />
            </div>
          )}

          <div className="subcard" style={{ overflowX: 'auto' }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Institución</th>
                  <th>Docs</th>
                  <th>Citas</th>
                  <th>FWCI</th>
                  <th>% Top 10%</th>
                  <th>% OA Total</th>
                  <th>% Diamante</th>
                  <th>APC USD</th>
                  <th>Ahorro Diamante</th>
                </tr>
              </thead>
              <tbody>
                {(result.comparison || []).map((row) => (
                  <tr key={row.institution_ror}>
                    <td><strong>{row.short_name}</strong></td>
                    <td>{Number(row.num_documents).toLocaleString('es-MX')}</td>
                    <td>{Number(row.times_cited).toLocaleString('es-MX')}</td>
                    <td>{row.fwci_avg}</td>
                    <td>{row.pct_top_10}%</td>
                    <td>{row.pct_oa_total}%</td>
                    <td>{row.pct_oa_diamond}%</td>
                    <td>${Number(row.estimated_apc_paid_usd).toLocaleString('en-US')}</td>
                    <td style={{ color: '#047857', fontWeight: 600 }}>
                      ${Number(row.estimated_diamond_savings_usd).toLocaleString('en-US')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  )
}
