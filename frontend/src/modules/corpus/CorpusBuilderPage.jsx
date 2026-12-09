import React, { useEffect, useState } from 'react'
import { Bot, Code2, Play, Save, Search } from 'lucide-react'
import { buildCopilotUrl } from '../../config/portalConfig'
import {
  compileWosQuery,
  createCorpusJob,
  fetchCorpusJob,
  fetchSavedCorpuses,
  previewCorpus,
  saveCorpus,
} from '../../api/client'

export function CorpusBuilderPage() {
  const [wosQuery, setWosQuery] = useState('TS=("complex networks") AND PY=(2020-2025)')
  const [compiled, setCompiled] = useState(null)
  const [preview, setPreview] = useState(null)
  const [packageName, setPackageName] = useState('Corpus_TlachIA_Demo')
  const [savedList, setSavedList] = useState([])
  const [job, setJob] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const refreshSaved = () => {
    fetchSavedCorpuses()
      .then((res) => setSavedList(res.items || []))
      .catch(() => {})
  }

  useEffect(() => {
    refreshSaved()
  }, [])

  const handleCompile = async () => {
    setError(null)
    try {
      const res = await compileWosQuery({ query: wosQuery, use_cte: true })
      setCompiled(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message)
    }
  }

  const handlePreview = async () => {
    setBusy(true)
    setError(null)
    try {
      const res = await previewCorpus({ wos_query: wosQuery, limit: 15 })
      setPreview(res)
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message)
    } finally {
      setBusy(false)
    }
  }

  const handleSaveCorpus = async () => {
    setError(null)
    try {
      await saveCorpus({
        owner_orcid: '0000-0000-0000-0000',
        corpus_name: packageName,
        source_mode: 'wos',
        filters: { wos_query: wosQuery },
        total_works_estimated: preview?.total || 0,
      })
      refreshSaved()
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message)
    }
  }

  const handleLaunchJob = async () => {
    setError(null)
    try {
      const created = await createCorpusJob({
        package_name: packageName,
        wos_query: wosQuery,
      })
      setJob(created)
      const poll = setInterval(async () => {
        try {
          const st = await fetchCorpusJob(created.job_id)
          setJob(st)
          if (st.status === 'completed' || st.status === 'failed') {
            clearInterval(poll)
          }
        } catch {
          clearInterval(poll)
        }
      }, 1500)
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message)
    }
  }

  return (
    <div className="dim-section">
      <div className="dim-header">
        <div>
          <span className="dim-kicker">Constructor Avanzado · openalex_indicators_engine</span>
          <h2 className="dim-title">Constructor de Corpus y Motor Pushdown</h2>
          <p className="dim-subtitle">
            Compila sintaxis Web of Science (AST) a SQL ClickHouse, previsualiza el universo documental y ejecuta indicadores en cola gobernada.
          </p>
        </div>
      </div>

      <div className="subcard" style={{ marginBottom: '1rem' }}>
        <label htmlFor="wos-input" style={{ display: 'block', fontWeight: 600, marginBottom: '0.4rem' }}>
          Consulta WoS / Filtros
        </label>
        <textarea
          id="wos-input"
          className="input"
          rows={3}
          style={{ width: '100%', fontFamily: 'monospace' }}
          value={wosQuery}
          onChange={(e) => setWosQuery(e.target.value)}
        />

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem', marginTop: '0.75rem', alignItems: 'center' }}>
          <button type="button" className="btn btn-secondary" onClick={handleCompile}>
            <Code2 size={15} /> Compilar AST WoS
          </button>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={handlePreview}>
            <Search size={15} /> {busy ? 'Consultando...' : 'Vista previa en ClickHouse'}
          </button>
          <input
            className="input"
            value={packageName}
            onChange={(e) => setPackageName(e.target.value)}
            placeholder="Nombre del paquete"
          />
          <button type="button" className="btn btn-secondary" onClick={handleSaveCorpus}>
            <Save size={15} /> Guardar corpus
          </button>
          <button type="button" className="btn btn-primary" onClick={handleLaunchJob}>
            <Play size={15} /> Calcular paquete de indicadores
          </button>
          <a
            className="btn btn-accent"
            href={buildCopilotUrl({ packageName })}
            target="_blank"
            rel="noreferrer"
          >
            <Bot size={15} /> Abrir en Copiloto
          </a>
        </div>
      </div>

      {error && <div className="alert-box alert-error" style={{ marginBottom: '1rem' }}>{JSON.stringify(error)}</div>}

      {compiled && (
        <div className="subcard" style={{ marginBottom: '1rem' }}>
          <strong>SQL Compilado ({compiled.valid ? 'Válido' : 'Error'}):</strong>
          <pre style={{ background: '#0f172a', color: '#e2e8f0', padding: '0.75rem', borderRadius: 8, overflowX: 'auto', fontSize: '0.8rem' }}>
            {compiled.sql_where || (compiled.errors || []).join('\n')}
          </pre>
        </div>
      )}

      {job && (
        <div className="alert-box" style={{ marginBottom: '1rem' }}>
          <strong>Job {job.job_id}:</strong> {job.status} ({job.progress || 0}%) — {job.stage || ''}
          {job.result_path && <div>Salida: <code>{job.result_path}</code></div>}
        </div>
      )}

      <div className="grid-2">
        <div className="subcard">
          <h3 style={{ marginTop: 0, fontSize: '1rem' }}>
            Muestra de Documentos {preview ? `(${Number(preview.total).toLocaleString('es-MX')} totales)` : ''}
          </h3>
          {preview ? (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Año</th>
                  <th>Título</th>
                  <th>Citas</th>
                </tr>
              </thead>
              <tbody>
                {(preview.items || []).map((w) => (
                  <tr key={w.id}>
                    <td>{w.publication_year}</td>
                    <td>{w.title}</td>
                    <td>{w.cited_by_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>
              Haz clic en &ldquo;Vista previa en ClickHouse&rdquo; para inspeccionar el universo del corpus.
            </div>
          )}
        </div>

        <div className="subcard">
          <h3 style={{ marginTop: 0, fontSize: '1rem' }}>Corpus Guardados ({savedList.length})</h3>
          <table className="data-table">
            <thead>
              <tr>
                <th>Nombre</th>
                <th>Modo</th>
                <th>Estimado</th>
              </tr>
            </thead>
            <tbody>
              {savedList.map((c) => (
                <tr key={c.corpus_id}>
                  <td>{c.corpus_name}</td>
                  <td>{c.source_mode}</td>
                  <td>{Number(c.total_works_estimated || 0).toLocaleString('es-MX')}</td>
                </tr>
              ))}
              {savedList.length === 0 && (
                <tr>
                  <td colSpan={3} style={{ color: 'var(--text-muted)' }}>Aún no hay corpus guardados.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
