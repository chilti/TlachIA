import React from 'react'
import { Activity, BarChart3, Bot, Compass, Layers } from 'lucide-react'
import { buildCopilotUrl } from '../../config/portalConfig'

export function TopNavBar({ activeView, onNavigate, activeTenant, portalMode }) {
  const features = activeTenant?.features || {}
  const allowBenchmark = features.enable_benchmarking !== false
  const allowCorpus = features.enable_corpus_builder !== false && portalMode !== 'institutional'
  const allowCopilot = features.enable_copilot !== false

  return (
    <header className="topbar">
      <div className="topbar-brand">
        <span className="brand-pill">
          <Activity size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
          TlachIA
        </span>
        <div>
          <strong style={{ fontSize: '0.95rem' }}>
            {portalMode === 'institutional' && activeTenant
              ? `${activeTenant.short_name} · Portal Cienciométrico`
              : 'Plataforma Unificada de Inteligencia Científica'}
          </strong>
        </div>
      </div>

      <nav className="topbar-nav" aria-label="Navegación principal">
        <button
          type="button"
          className={`nav-btn ${activeView === 'panorama' ? 'active' : ''}`}
          onClick={() => onNavigate('panorama')}
        >
          <Compass size={15} />
          Panorama (7 Dimensiones)
        </button>

        {allowBenchmark && (
          <button
            type="button"
            className={`nav-btn ${activeView === 'benchmark' ? 'active' : ''}`}
            onClick={() => onNavigate('benchmark')}
          >
            <BarChart3 size={15} />
            Benchmarking
          </button>
        )}

        {allowCorpus && (
          <button
            type="button"
            className={`nav-btn ${activeView === 'corpus' ? 'active' : ''}`}
            onClick={() => onNavigate('corpus')}
          >
            <Layers size={15} />
            Constructor de Corpus
          </button>
        )}

        {allowCopilot && (
          <a
            className="nav-btn"
            href={buildCopilotUrl({ tenantSlug: activeTenant?.slug })}
            target="_blank"
            rel="noreferrer"
          >
            <Bot size={15} />
            Copiloto TlachIA
          </a>
        )}
      </nav>
    </header>
  )
}
