import React, { useEffect, useState } from 'react'
import { Cpu, Play } from 'lucide-react'
import {
  fetchTopologyHardware,
  fetchTopologyJob,
  fetchTopologyResult,
  runSomTopology,
  runUmapTopology,
} from '../../api/client'
import { PlotlyChart } from '../../components/common/PlotlyChart'

const DEMO_MATRIX = [
  [120, 1.4, 22, 65, 30],
  [95, 1.1, 15, 58, 25],
  [210, 1.8, 31, 72, 42],
  [45, 0.8, 8, 40, 12],
  [160, 1.5, 25, 68, 38],
  [80, 1.0, 11, 51, 20],
]

export function TopologyExplorer({ defaultLabels = [] }) {
  const [tab, setTab] = useState('som')
  const [hardware, setHardware] = useState(null)
  const [packageName, setPackageName] = useState('')
  const [rows, setRows] = useState(4)
  const [cols, setCols] = useState(4)
  const [epochs, setEpochs] = useState(40)
  const [nComponents, setNComponents] = useState(2)
  const [statusMsg, setStatusMsg] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [running, setRunning] = useState(false)

  useEffect(() => {
    fetchTopologyHardware()
      .then(setHardware)
      .catch(() => {})
  }, [])

  const pollJob = (jobId, cacheKey) => {
    const timer = setInterval(async () => {
      try {
        const st = await fetchTopologyJob(jobId)
        setStatusMsg(`${st.status} (${st.progress}%) — ${st.stage || ''}`)
        if (st.status === 'completed') {
          clearInterval(timer)
          const res = await fetchTopologyResult(cacheKey)
          setResult(res)
          setRunning(false)
        } else if (st.status === 'failed') {
          clearInterval(timer)
          setError(st.error_message || 'Error ejecutando topología')
          setRunning(false)
        }
      } catch (err) {
        clearInterval(timer)
        setError(err?.message)
        setRunning(false)
      }
    }, 600)
  }

  const handleRun = async () => {
    setRunning(true)
    setError(null)
    setStatusMsg('Enviando tarea a cola GPU/CPU...')
    try {
      const useDemo = !packageName.trim()
      const labels = useDemo
        ? DEMO_MATRIX.map((_, idx) => defaultLabels[idx] || `Entidad ${idx + 1}`)
        : undefined

      const res =
        tab === 'som'
          ? await runSomTopology({
              source_type: 'package',
              package_name: packageName.trim() || null,
              rows,
              cols,
              epochs,
              data_matrix: useDemo ? DEMO_MATRIX : null,
              labels,
            })
          : await runUmapTopology({
              source_type: 'package',
              mode: 'indicators',
              package_name: packageName.trim() || null,
              n_components: nComponents,
              data_matrix: useDemo ? DEMO_MATRIX : null,
              labels,
            })

      if (res.cached && res.result) {
        setStatusMsg(`Resultado recuperado de caché (${res.cache_key})`)
        setResult(res.result)
        setRunning(false)
      } else if (res.job_id) {
        pollJob(res.job_id, res.cache_key)
      }
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Error lanzando cálculo topológico')
      setRunning(false)
    }
  }

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          <button
            type="button"
            className={`btn ${tab === 'som' ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setTab('som')}
          >
            Mapa Auto-Organizado (SOM)
          </button>
          <button
            type="button"
            className={`btn ${tab === 'umap' ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => setTab('umap')}
          >
            Proyección UMAP
          </button>
        </div>

        {hardware && (
          <span className="meta-badge" style={{ background: '#e2e8f0', color: '#0f172a' }}>
            <Cpu size={14} /> {hardware.device}
          </span>
        )}
      </div>

      <div className="subcard" style={{ marginBottom: '1rem', display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'flex-end' }}>
        <div className="control-group">
          <label style={{ color: 'var(--text-muted)' }}>Paquete exportado (vacío = muestra demo)</label>
          <input
            className="input"
            placeholder="Ej. Corpus_TlachIA_Demo"
            value={packageName}
            onChange={(e) => setPackageName(e.target.value)}
          />
        </div>

        {tab === 'som' ? (
          <>
            <div className="control-group">
              <label style={{ color: 'var(--text-muted)' }}>Filas</label>
              <input type="number" className="input" style={{ width: 75 }} value={rows} onChange={(e) => setRows(Number(e.target.value) || 4)} />
            </div>
            <div className="control-group">
              <label style={{ color: 'var(--text-muted)' }}>Cols</label>
              <input type="number" className="input" style={{ width: 75 }} value={cols} onChange={(e) => setCols(Number(e.target.value) || 4)} />
            </div>
            <div className="control-group">
              <label style={{ color: 'var(--text-muted)' }}>Épocas</label>
              <input type="number" className="input" style={{ width: 85 }} value={epochs} onChange={(e) => setEpochs(Number(e.target.value) || 40)} />
            </div>
          </>
        ) : (
          <div className="control-group">
            <label style={{ color: 'var(--text-muted)' }}>Dimensiones</label>
            <select className="select" value={nComponents} onChange={(e) => setNComponents(Number(e.target.value))}>
              <option value={2}>2D</option>
              <option value={3}>3D</option>
            </select>
          </div>
        )}

        <button type="button" className="btn btn-primary" disabled={running} onClick={handleRun}>
          <Play size={15} /> {running ? 'Calculando...' : 'Ejecutar análisis'}
        </button>
      </div>

      {statusMsg && <div className="alert-box" style={{ marginBottom: '0.75rem' }}>{statusMsg}</div>}
      {error && <div className="alert-box alert-error" style={{ marginBottom: '0.75rem' }}>{String(error)}</div>}

      {result?.chart && (
        <div className="subcard">
          <PlotlyChart figure={result.chart} style={{ width: '100%', height: '410px' }} />
        </div>
      )}
    </div>
  )
}
