import React from 'react'
import { KpiTooltip } from '../common/KpiTooltip'

const fmt = (n) => Number(n || 0).toLocaleString('es-MX')

export function Dim1MagnitudeImpact({ sectionRef, data, loading, error, sniiTotal }) {
  const k = data?.kpis || {}

  return (
    <section id="dim-1" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 1 · Magnitud e Impacto Global</span>
          <h2 className="dim-title">¿Qué tamaño tenemos y cuánto trasciende nuestra investigación?</h2>
          <p className="dim-subtitle">
            Indicadores normalizados de producción, citación y ciencia abierta en el periodo seleccionado.
          </p>
        </div>
      </div>

      {loading && <div className="alert-box">Cargando indicadores principales...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && (
        <>
          <div className="kpi-grid-5">
            <div className="kpi-card">
              <div className="kpi-label">
                <span>Documentos Indexados</span>
                <KpiTooltip text="Total de trabajos científicos con firma ROR institucional en el periodo." />
              </div>
              <div className="kpi-value">{fmt(k.num_documents)}</div>
              <div className="kpi-foot">{k.pct_docs_cited}% citados al menos 1 vez</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>Citas Acumuladas</span>
                <KpiTooltip text="Suma de citas registradas en OpenAlex para los documentos del periodo." />
              </div>
              <div className="kpi-value">{fmt(k.times_cited)}</div>
              <div className="kpi-foot">{k.cites_per_doc} citas / documento</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>FWCI Promedio</span>
                <KpiTooltip text="Field-Weighted Citation Impact: 1.0 representa la media mundial por campo y año." />
              </div>
              <div className="kpi-value">{k.fwci_avg}</div>
              <div className="kpi-foot">
                {k.fwci_avg >= 1.0 ? 'Sobre la media mundial (1.0)' : 'Bajo la media mundial (1.0)'}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>% Top 10%</span>
                <KpiTooltip text="Proporción de publicaciones ubicadas en el decil superior mundial de su subcampo." />
              </div>
              <div className="kpi-value">{k.pct_top_10}%</div>
              <div className="kpi-foot">{fmt(k.docs_top_10)} documentos</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>% Acceso Abierto</span>
                <KpiTooltip text="Incluye vías Diamante, Gold APC, Hybrid, Green y Bronze." />
              </div>
              <div className="kpi-value">{k.pct_oa_total}%</div>
              <div className="kpi-foot">
                {sniiTotal ? `${fmt(sniiTotal)} investigadores SNII` : `${k.pct_oa_diamond}% vía Diamante`}
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="subcard">
              <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Excelencia y Calidad Editorial</h3>
              <table className="data-table">
                <tbody>
                  <tr>
                    <td>Excelencia Top 1%</td>
                    <td><strong>{k.pct_top_1}%</strong> ({fmt(k.docs_top_1)} docs)</td>
                  </tr>
                  <tr>
                    <td>Percentil promedio</td>
                    <td><strong>{k.avg_percentile}</strong> / 100</td>
                  </tr>
                  <tr>
                    <td>Revistas en DOAJ</td>
                    <td><strong>{k.pct_doaj}%</strong></td>
                  </tr>
                  <tr>
                    <td>Núcleo CWTS Core</td>
                    <td><strong>{k.pct_cwts_core}%</strong></td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="subcard">
              <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Alcance, Colaboración e Integridad</h3>
              <table className="data-table">
                <tbody>
                  <tr>
                    <td>Colaboración Internacional</td>
                    <td><strong>{k.pct_international}%</strong></td>
                  </tr>
                  <tr>
                    <td>Cooperación Sur Global</td>
                    <td><strong>{k.pct_global_south}%</strong></td>
                  </tr>
                  <tr>
                    <td>Colaboración con Industria</td>
                    <td><strong>{k.pct_industry}%</strong></td>
                  </tr>
                  <tr>
                    <td>Retractaciones / Paratexto</td>
                    <td><strong>{k.pct_retracted}%</strong> / {k.pct_paratext}%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
