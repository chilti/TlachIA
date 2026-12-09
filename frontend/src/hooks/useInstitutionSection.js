import { useEffect, useRef, useState } from 'react'
import { fetchInstitutionSection } from '../api/client'

/**
 * Progressive section loader using IntersectionObserver.
 * Fetches `/api/v1/institutions/{slug}/{section}` only when visible in viewport
 * and automatically refreshes when slug or temporal window changes.
 */
export function useInstitutionSection(slug, section, params = {}, enabled = true) {
  const ref = useRef(null)
  const [visible, setVisible] = useState(false)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const paramsKey = JSON.stringify(params)

  useEffect(() => {
    if (!enabled) return
    const el = ref.current
    if (!el) return

    if (typeof IntersectionObserver === 'undefined') {
      setVisible(true)
      return
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setVisible(true)
          observer.disconnect()
        }
      },
      { rootMargin: '180px 0px' }
    )
    observer.observe(el)
    return () => observer.disconnect()
  }, [enabled, slug])

  useEffect(() => {
    if (!enabled || !visible || !slug) return
    let cancelled = false
    setLoading(true)
    setError(null)

    fetchInstitutionSection(slug, section, params)
      .then((res) => {
        if (!cancelled) setData(res)
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err?.response?.data?.detail || err?.message || 'Error consultando sección')
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [enabled, visible, slug, section, paramsKey])

  return { ref, data, loading, error, visible }
}
