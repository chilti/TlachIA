/**
 * Portal deployment mode configuration & dynamic CSS theme application.
 * Supports PORTAL_MODE="suite" (multi-institution) and "institutional" (dedicated portal).
 */

export const PORTAL_MODE = import.meta.env.VITE_PORTAL_MODE || 'suite'
export const DEFAULT_TENANT_SLUG = import.meta.env.VITE_DEFAULT_TENANT || 'unam'
export const LIBRECHAT_URL = import.meta.env.VITE_LIBRECHAT_URL || 'http://localhost:3080'

export function applyTenantTheme(tenant) {
  if (!tenant?.branding || typeof document === 'undefined') return
  const root = document.documentElement
  if (tenant.branding.primary_color) {
    root.style.setProperty('--tenant-primary', tenant.branding.primary_color)
  }
  if (tenant.branding.accent_color) {
    root.style.setProperty('--tenant-accent', tenant.branding.accent_color)
  }
}

export function buildCopilotUrl({ tenantSlug, packageName } = {}) {
  const params = new URLSearchParams()
  if (tenantSlug) params.set('tenant', tenantSlug)
  if (packageName) params.set('corpus', packageName)
  const qs = params.toString()
  return qs ? `${LIBRECHAT_URL}/?${qs}` : LIBRECHAT_URL
}
