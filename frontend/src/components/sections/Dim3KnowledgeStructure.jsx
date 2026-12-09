import React, { useMemo } from 'react'
import { Network } from 'lucide-react'
import { PlotlyChart } from '../common/PlotlyChart'

export function Dim3KnowledgeStructure({
  sectionRef,
  data,
  loading,
  error,
  enableTopology,
  onOpenTopology,
}) {
  const sunburstFig = useMemo(() => {
    const taxonomy = data?.taxonomy || []
    if (!taxonomy.length) return null

    const nodeValues = new Map()
    const nodeParents = new Map()
    const nodeLabels = new Map()

    for (const row of taxonomy.slice(0, 80)) {
      const domId = `D:${row.domain}`
      const fldId = `F:${row.domain}>${row.field}`
      const subId = `S:${row.domain}>${row.field}>${row.subfield}`
      const cnt = Number(row.doc_count || 0)

      nodeLabels.set(domId, row.domain)
      nodeParents.set(domId, '')
      nodeValues.set(domId, (nodeValues.get(domId) || 0) + cnt)

      nodeLabels.set(fldId, row.field)
      nodeParents.set(fldId, domId)
      nodeValues.set(fldId, (nodeValues.get(fldId) || 0) + cnt)

      nodeLabels.set(subId, row.subfield)
      nodeParents.set(subId, fldId)
      nodeValues.set(subId, (nodeValues.get(subId) || 0) + cnt)
    }

    const ids = Array.from(nodeValues.keys())
    return {
      data: [
        {
          type: 'sunburst',
          ids,
          labels: ids.map((id) => nodeLabels.get(id)),
          parents: ids.map((id) => nodeParents.get(id)),
          values: ids.map((id) => nodeValues.get(id)),
          branchvalues: 'total',
          maxdepth: 3,
        },
      ],
      layout: {
        title: 'Taxonomía Jerárquica (Dominio → Campo → Subcampo)',
        margin: { l: 10, r: 10, t: 45, b: 10 },
      },
    }
  }, [data])

  return (
    <section id="dim-3" ref={sectionRef} className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Dimensión 3 · Arquitectura del Conocimiento</span>
          <h2 className="dim-title">¿Qué investigamos y cuál es nuestra concentración disciplinar?</h2>
          <p className="dim-subtitle">
            Índice de Gini temático, distribución jerárquica OpenAlex y acceso bajo demanda a mapas topológicos SOM / UMAP.
          </p>
        </div>

        {enableTopology && (
          <button type="button" className="btn btn-primary" onClick={onOpenTopology}>
            <Network size={16} />
            Explorar Topología SOM / UMAP
          </button>
        )}
      </div>

      {loading && <div className="alert-box">Cargando perfil temático...</div>}
      {error && <div className="alert-box alert-error">{error}</div>}

      {data && (
        <div className="grid-2">
          <div className="subcard">
            <div className="grid-3" style={{ marginBottom: '1rem' }}>
              <div className="kpi-card">
                <div className="kpi-label">Gini Temático</div>
                <div className="kpi-value" style={{ fontSize: '1.45rem' }}>{data.gini_index}</div>
                <div className="kpi-foot">0 = diverso · 1 = concentrado</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Dominios Activos</div>
                <div className="kpi-value" style={{ fontSize: '1.45rem' }}>{data.active_domains}</div>
                <div className="kpi-foot">Principal: {data.top_domain || 'N/A'}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Tópicos Únicos</div>
                <div className="kpi-value" style={{ fontSize: '1.45rem' }}>{data.unique_topics}</div>
                <div className="kpi-foot">Muestra top 250</div>
              </div>
            </div>

            <table className="data-table">
              <thead>
                <tr>
                  <th>Tópico</th>
                  <th>Campo</th>
                  <th>Docs</th>
                  <th>FWCI</th>
                </tr>
              </thead>
              <tbody>
                {(data.taxonomy || []).slice(0, 8).map((row, idx) => (
                  <tr key={`${row.topic}-${idx}`}>
                    <td>{row.topic}</td>
                    <td>{row.field}</td>
                    <td>{Number(row.doc_count).toLocaleString('es-MX')}</td>
                    <td>{row.fwci_avg}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="subcard">
            {sunburstFig ? (
              <PlotlyChart figure={sunburstFig} style={{ width: '100%', height: '390px' }} />
            ) : (
              <div className="alert-box">Sin datos taxonómicos para el rango elegido.</div>
            )}
          </div>
        </div>
      )}
    </section>
  )
}
