import React from 'react'

export function KpiTooltip({ text }) {
  if (!text) return null
  return (
    <span className="tooltip-trigger" aria-label={text}>
      ?
      <span className="tooltip-box">{text}</span>
    </span>
  )
}
