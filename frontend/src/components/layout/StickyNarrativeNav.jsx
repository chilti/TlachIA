import React from 'react'

const DIMENSIONS = [
  { id: 'dim-1', label: '1. Magnitud' },
  { id: 'dim-2', label: '2. Trayectoria & OA' },
  { id: 'dim-3', label: '3. Conocimiento' },
  { id: 'dim-4', label: '4. Colaboración' },
  { id: 'dim-5', label: '5. Sostenibilidad (ODS)' },
  { id: 'dim-6', label: '6. Claustro SNII' },
  { id: 'dim-7', label: '7. Evidencia e IA' },
]

export function StickyNarrativeNav({ showSnii = true }) {
  const scrollTo = (id) => {
    const el = document.getElementById(id)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className="sticky-nav" role="navigation" aria-label="Dimensiones estratégicas">
      {DIMENSIONS.filter((d) => showSnii || d.id !== 'dim-6').map((dim) => (
        <button
          key={dim.id}
          type="button"
          className="sticky-pill"
          onClick={() => scrollTo(dim.id)}
        >
          {dim.label}
        </button>
      ))}
    </div>
  )
}
