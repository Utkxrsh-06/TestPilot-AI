import axios from 'axios'

export type Project = { id: string; name: string; website_url: string; created_at: string }
export type Result = { name: string; status: string; duration_ms: number; message?: string; screenshot?: string; console_errors: string[] }
export type Finding = { name: string; classification: string; severity: string; confidence: string; expected: string; actual: string; steps: string[]; screenshot?: string; console_errors: string[] }
export type Run = {
  id: string; project_id: string; instructions: string; status: string; created_at: string; completed_at?: string
  state?: { results?: Result[]; evaluation?: { counts: Record<string, number>; findings: Finding[] }; suite?: { tests: { name: string }[] } }
}
export type RunEvent = { id: number; kind: string; payload: { stage?: string; completed_cases?: number; total_cases?: number }; created_at: string }
export const api = axios.create({ baseURL: '/api/v1', timeout: 15000 })
export const errorMessage = (error: unknown) => axios.isAxiosError(error)
  ? (typeof error.response?.data?.detail === 'string' ? error.response.data.detail : 'Unable to reach the API. Check the backend and database connection.')
  : 'An unexpected error occurred.'
export const socketUrl = (id: string) => `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/v1/test-runs/${id}/events`
export const reportUrl = (id: string, format: 'html' | 'pdf') => `/api/v1/test-runs/${id}/report?format=${format}`
export const dateTime = (date: string) => new Date(date).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
