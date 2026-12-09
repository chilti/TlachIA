import React, { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import { StickyNarrativeNav } from '../../components/layout/StickyNarrativeNav'
import { Dim1MagnitudeImpact } from '../../components/sections/Dim1MagnitudeImpact'
import { Dim2TrajectoryPublishing } from '../../components/sections/Dim2TrajectoryPublishing'
import { Dim3KnowledgeStructure } from '../../components/sections/Dim3KnowledgeStructure'
import { Dim4CollaborationNetwork } from '../../components/sections/Dim4CollaborationNetwork'
import { Dim5SustainabilitySDGs } from '../../components/sections/Dim5SustainabilitySDGs'
import { Dim6SniiSubdepsPreview } from '../../components/sections/Dim6SniiSubdepsPreview'
import { Dim7EvidenceAndAI } from '../../components/sections/Dim7EvidenceAndAI'
import { useInstitutionSection } from '../../hooks/useInstitutionSection'
import { TopologyExplorer } from '../topology/TopologyExplorer'

const PERIOD_PRESETS = {
  recent5: { label: 'Últimos 5 años (2021–2025)', from: 2021, to: 2025 },
  recent10: { label: 'Últimos 10 años (2016–2025)', from: 2016, to: 2025 },
  historic: { label: 'Histórico (1980–2026)', from: 1980, to: 2026 },
}

export function InstitutionTemplatePage({
  tenants,
  activeTenant,
  onSelectTenant,
  portalMode,
  onOpenBenchmark,
}) {
  const [preset, setPreset] = useState('recent5')
  const [yearFrom, setYearFrom] = useState(2021)
  const [yearTo, setYearTo] = useState(2025)
  const [selectedSdg, setSelectedSdg] = useState(null)
  const [worksFilters, setWorksFilters] = useState({ page: 1, page_size: 20, q: '', oa_status: null, sdg_id: null })
  const [topologyOpen, setTopologyOpen] = useState(false)

  const slug = activeTenant?.slug
  const features = activeTenant?.features || {}
  const showSnii = Boolean(features.show_snii_subdependencies_preview)
  const rangeParams = { year_from: yearFrom, year_to: yearTo }

  const overview = useInstitutionSection(slug, 'overview', rangeParams, Boolean(slug))
  const themes = useInstitutionSection(slug, 'themes', rangeParams, Boolean(slug))
  const collab = useInstitutionSection(slug, 'collaboration', rangeParams, Boolean(slug))
  const sdgs = useInstitutionSection(slug, 'sdgs', rangeParams, Boolean(slug))
  const snii = useInstitutionSection(slug, 'snii-preview', {}, Boolean(slug) && showSnii)
  const works = useInstitutionSection(
    slug,
    'works',
    { ...rangeParams, ...worksFilters },
    Boolean(slug)
  )

  const applyPreset = (key) => {
    setPreset(key)
    const p = PERIOD_PRESETS[key]
    if (p) {
      setYearFrom(p.from)
      setYearTo(p.to)
    }
  }

  const handleSelectSdg = (sdgId) => {
    setSelectedSdg(sdgId)
    setWorksFilters((prev) => ({ ...prev, sdg_id: sdgId, page: 1 }))
    if (sdgId) {
      const el = document.getElementById('dim-7')
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }

  if (!activeTenant) {
    return <div className="alert-box">No hay instituciones configuradas en el catálogo.</div>
  }

  return (
    <div>
      <section className="hero-header">
        <div>
          <div style={{ fontSize: '0.78rem', textTransform: 'uppercase', letterSpacing: '0.06em', opacity: 0.85 }}>
            {activeTenant.entity_scope === 'faculty' ? 'Dependencia / Facultad' : 'Institución'}
          </div>
          <h1 style={{ margin: '0.25rem 0', fontSize: '1.85rem' }}>{activeTenant.name}</h1>
          <div className="badge-row">
            <a className="meta-badge" href={activeTenant.ror_id} target="_blank" rel="noreferrer">
              ROR: {activeTenant.ror_id.replace('https://ror.org/', '')} <ExternalLink size={12} />
            </a>
            <a className="meta-badge" href={activeTenant.openalex_id} target="_blank" rel="noreferrer">
              OpenAlex: {activeTenant.openalex_id.replace('https://openalex.org/', '')} <ExternalLink size={12} />
            </a>
            <span className="meta-badge">Firma Institucional (ROR)</span>
          </div>
        </div>

        <div className="header-controls">
          {(portalMode !== 'institutional' || tenants.length > 1) && (
            <div className="control-group">
              <label htmlFor="tenant-select">Entidad activa</label>
              <select
                id="tenant-select"
                className="select"
                value={activeTenant.slug}
                onChange={(e) => onSelectTenant(e.target.value)}
              >
                {tenants.map((t) => (
                  <option key={t.slug} value={t.slug}>
                    {t.short_name} — {t.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="control-group">
            <label htmlFor="period-select">Ventana temporal</label>
            <select
              id="period-select"
              className="select"
              value={preset}
              onChange={(e) => applyPreset(e.target.value)}
            >
              {Object.entries(PERIOD_PRESETS).map(([key, item]) => (
                <option key={key} value={key}>{item.label}</option>
              ))}
              <option value="custom">Personalizado</option>
            </select>
          </div>

          <div className="control-group">
            <label htmlFor="year-from">Desde</label>
            <input
              id="year-from"
              type="number"
              className="input"
              style={{ width: 92 }}
              value={yearFrom}
              onChange={(e) => {
                setPreset('custom')
                setYearFrom(Number(e.target.value) || 2015)
              }}
            />
          </div>

          <div className="control-group">
            <label htmlFor="year-to">Hasta</label>
            <input
              id="year-to"
              type="number"
              className="input"
              style={{ width: 92 }}
              value={yearTo}
              onChange={(e) => {
                setPreset('custom')
                setYearTo(Number(e.target.value) || 2025)
              }}
            />
          </div>
        </div>
      </section>

      <StickyNarrativeNav showSnii={showSnii} />

      <Dim1MagnitudeImpact
        sectionRef={overview.ref}
        data={overview.data}
        loading={overview.loading}
        error={overview.error}
        sniiTotal={snii.data?.total_researchers}
      />

      <Dim2TrajectoryPublishing
        sectionRef={overview.ref}
        data={overview.data}
        loading={overview.loading}
        error={overview.error}
        enableBenchmarking={features.enable_benchmarking !== false}
        onOpenBenchmark={onOpenBenchmark}
      />

      <Dim3KnowledgeStructure
        sectionRef={themes.ref}
        data={themes.data}
        loading={themes.loading}
        error={themes.error}
        enableTopology={features.enable_topology !== false}
        onOpenTopology={() => setTopologyOpen(true)}
      />

      <Dim4CollaborationNetwork
        sectionRef={collab.ref}
        data={collab.data}
        loading={collab.loading}
        error={collab.error}
      />

      <Dim5SustainabilitySDGs
        sectionRef={sdgs.ref}
        data={sdgs.data}
        loading={sdgs.loading}
        error={sdgs.error}
        selectedSdg={selectedSdg}
        onSelectSdg={handleSelectSdg}
      />

      <Dim6SniiSubdepsPreview
        sectionRef={snii.ref}
        data={snii.data}
        loading={snii.loading}
        error={snii.error}
        enabled={showSnii}
      />

      <Dim7EvidenceAndAI
        sectionRef={works.ref}
        tenant={activeTenant}
        data={works.data}
        loading={works.loading}
        error={works.error}
        filters={worksFilters}
        onFilterChange={(patch) => setWorksFilters((prev) => ({ ...prev, ...patch }))}
        onPageChange={(page) => setWorksFilters((prev) => ({ ...prev, page }))}
      />

      {topologyOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h2 style={{ margin: 0 }}>Explorador Topológico SOM / UMAP ({activeTenant.short_name})</h2>
              <button type="button" className="btn btn-secondary" onClick={() => setTopologyOpen(false)}>
                Cerrar
              </button>
            </div>
            <TopologyExplorer defaultLabels={(themes.data?.taxonomy || []).slice(0, 12).map((t) => t.topic)} />
          </div>
        </div>
      )}
    </div>
  )
}
