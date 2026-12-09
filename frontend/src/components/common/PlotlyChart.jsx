import React, { useEffect, useRef } from 'react'
import Plotly from 'plotly.js-dist-min'

export function PlotlyChart({ figure, style = { width: '100%', height: '360px' } }) {
  const containerRef = useRef(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el || !figure) return

    Plotly.react(
      el,
      figure.data || [],
      {
        autosize: true,
        ...(figure.layout || {}),
      },
      {
        responsive: true,
        displaylogo: false,
      }
    )

    const handleResize = () => {
      if (containerRef.current) {
        Plotly.Plots.resize(containerRef.current)
      }
    }
    window.addEventListener('resize', handleResize)
    return () => {
      window.removeEventListener('resize', handleResize)
    }
  }, [figure])

  useEffect(() => {
    return () => {
      if (containerRef.current) {
        Plotly.purge(containerRef.current)
      }
    }
  }, [])

  return <div ref={containerRef} style={style} />
}
