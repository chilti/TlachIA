import axios from 'axios'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
})

export const fetchTenants = () => api.get('/api/v1/tenants').then((r) => r.data)
export const fetchTenantDetail = (slug) => api.get(`/api/v1/tenants/${slug}`).then((r) => r.data)

export const fetchInstitutionSection = (slug, section, params = {}) =>
  api.get(`/api/v1/institutions/${slug}/${section}`, { params }).then((r) => r.data)

export const compareInstitutions = (payload) =>
  api.post('/api/v1/benchmark/compare', payload).then((r) => r.data)

export const compileWosQuery = (payload) =>
  api.post('/api/v1/corpus/compile-wos', payload).then((r) => r.data)

export const previewCorpus = (payload) =>
  api.post('/api/v1/corpus/preview', payload).then((r) => r.data)

export const saveCorpus = (payload) =>
  api.post('/api/v1/corpus/save', payload).then((r) => r.data)

export const fetchSavedCorpuses = () =>
  api.get('/api/v1/corpus/saved').then((r) => r.data)

export const createCorpusJob = (payload) =>
  api.post('/api/v1/corpus/jobs', payload).then((r) => r.data)

export const fetchCorpusJob = (jobId) =>
  api.get(`/api/v1/corpus/jobs/${jobId}`).then((r) => r.data)

export const fetchTopologyHardware = () =>
  api.get('/api/v1/topology/hardware').then((r) => r.data)

export const runSomTopology = (payload) =>
  api.post('/api/v1/topology/som', payload).then((r) => r.data)

export const runUmapTopology = (payload) =>
  api.post('/api/v1/topology/umap', payload).then((r) => r.data)

export const fetchTopologyJob = (jobId) =>
  api.get(`/api/v1/topology/jobs/${jobId}`).then((r) => r.data)

export const fetchTopologyResult = (cacheKey) =>
  api.get(`/api/v1/topology/result/${cacheKey}`).then((r) => r.data)
