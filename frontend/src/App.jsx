import React, { useEffect, useState } from 'react'
import { fetchTenants } from './api/client'
import { TopNavBar } from './components/layout/TopNavBar'
import {
  DEFAULT_TENANT_SLUG,
  PORTAL_MODE,
  applyTenantTheme,
} from './config/portalConfig'
import { BenchmarkPage } from './modules/benchmark/BenchmarkPage'
import { CorpusBuilderPage } from './modules/corpus/CorpusBuilderPage'
import { InstitutionTemplatePage } from './modules/panorama/InstitutionTemplatePage'

export default function App() {
  const [tenants, setTenants] = useState([])
  const [portalMode, setPortalMode] = useState(PORTAL_MODE)
  const [selectedSlug, setSelectedSlug] = useState(DEFAULT_TENANT_SLUG)
  const [activeView, setActiveView] = useState('panorama')
  const [loadError, setLoadError] = useState(null)

  useEffect(() => {
    fetchTenants()
      .then((res) => {
        const list = res.tenants || []
        const effectiveMode = res.portal_mode || PORTAL_MODE
        setPortalMode(effectiveMode)
        setTenants(list)

        const targetSlug =
          (effectiveMode === 'institutional' && res.locked_tenant_slug) ||
          DEFAULT_TENANT_SLUG
        const matched = list.find((t) => t.slug === targetSlug) || list[0]
        if (matched) {
          setSelectedSlug(matched.slug)
          applyTenantTheme(matched)
        }
      })
      .catch((err) => {
        setLoadError(err?.message || 'No se pudo conectar con la API de TlachIA (/api/v1/tenants).')
      })
  }, [])

  const activeTenant = tenants.find((t) => t.slug === selectedSlug) || tenants[0] || null

  const handleSelectTenant = (slug) => {
    setSelectedSlug(slug)
    const target = tenants.find((t) => t.slug === slug)
    if (target) applyTenantTheme(target)
  }

  return (
    <div className="app-shell">
      <TopNavBar
        activeView={activeView}
        onNavigate={setActiveView}
        activeTenant={activeTenant}
        portalMode={portalMode}
      />

      <main className="page-container">
        {loadError && (
          <div className="alert-box alert-error" style={{ marginBottom: '1rem' }}>
            {loadError}
          </div>
        )}

        {activeView === 'panorama' && (
          <InstitutionTemplatePage
            tenants={tenants}
            activeTenant={activeTenant}
            onSelectTenant={handleSelectTenant}
            portalMode={portalMode}
            onOpenBenchmark={() => setActiveView('benchmark')}
          />
        )}

        {activeView === 'benchmark' && <BenchmarkPage tenants={tenants} />}

        {activeView === 'corpus' && portalMode !== 'institutional' && <CorpusBuilderPage />}
      </main>
    </div>
  )
}
