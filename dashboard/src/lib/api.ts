// this is where we talk to the backend lol
// lowkey hope it doesnt crash 🤞
import type { Machine, Job, Frame, JobReport } from '@/types'

const BASE = 'http://localhost:8000/api'

// Set NEXT_PUBLIC_FABOPS_API_TOKEN when the backend runs with
// FABOPS_API_TOKEN; without it every request would get a 401.
const API_TOKEN = process.env.NEXT_PUBLIC_FABOPS_API_TOKEN as string | undefined

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...extra }
  if (API_TOKEN) headers.Authorization = `Bearer ${API_TOKEN}`
  return headers
}

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
    this.name = 'ApiError'
  }
}

// generic fetch wrapper lowkey
async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { headers: authHeaders(), signal })
  if (!res.ok) throw new ApiError(res.status, await res.text())
  return res.json()
}

// sends data to the backend bestie
async function post<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: authHeaders(body ? { 'Content-Type': 'application/json' } : undefined),
    body: body ? JSON.stringify(body) : undefined,
    signal,
  })
  if (!res.ok) throw new ApiError(res.status, await res.text())
  return res.json()
}

// updates stuff (like git push but for the backend)
async function patch<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'PATCH',
    headers: authHeaders(),
    signal,
  })
  if (!res.ok) throw new ApiError(res.status, await res.text())
  return res.json()
}

/* ─── Machines ─────────────────────────────────────────────────── */
// gets the machines from the backend fr fr
export function getMachines(signal?: AbortSignal) {
  return get<Machine[]>('/machines', signal)
}

// gets ONE machine by its id (crazy right)
export function getMachine(id: number, signal?: AbortSignal) {
  return get<Machine>(`/machines/${id}`, signal)
}

// creates a new machine (yeet)
export function createMachine(data: { name: string; machine_type?: string; device_id?: string | null }, signal?: AbortSignal) {
  return post<Machine>('/machines', data, signal)
}

// updates the status (running/stopped/etc)
export function updateMachineStatus(id: number, status: string, signal?: AbortSignal) {
  return patch<Machine>(`/machines/${id}/status?status=${encodeURIComponent(status)}`, signal)
}

// changes what the machine is, which picks its vision prompt and references
export function updateMachineType(id: number, machineType: string, signal?: AbortSignal) {
  return patch<Machine>(`/machines/${id}/type?machine_type=${encodeURIComponent(machineType)}`, signal)
}

/* ─── Jobs ─────────────────────────────────────────────────────── */
// fetches all jobs
export function getJobs(signal?: AbortSignal) {
  return get<Job[]>('/jobs', signal)
}

// creates a new monitoring session lol
export function createJob(data: { machine_id: number; job_name: string; material?: string; estimated_duration?: number }, signal?: AbortSignal) {
  return post<Job>('/jobs', data, signal)
}

// changes the job status (completed/failed/etc)
export function updateJobStatus(id: number, status: string, signal?: AbortSignal) {
  return patch<Job>(`/jobs/${id}/status?status=${encodeURIComponent(status)}`, signal)
}

/* ─── Frames ───────────────────────────────────────────────────── */
// sends a frame to the AI for analysis (spooky)
export function analyzeFrame(data: { job_id: number; image: string }, signal?: AbortSignal) {
  return post<Frame>('/frames/analyze', data, signal)
}

/* ─── Reports ──────────────────────────────────────────────────── */
// gets ALL reports (the ai's opinion on everything)
export function getReports(signal?: AbortSignal) {
  return get<JobReport[]>('/reports', signal)
}

// gets ONE specific report by job id
export function getReport(jobId: number, signal?: AbortSignal) {
  return get<JobReport>(`/reports/${jobId}`, signal)
}

// downloads the Markdown export the backend builds from the same report dict
export async function downloadReportMarkdown(jobId: number): Promise<void> {
  const res = await fetch(`${BASE}/reports/${jobId}/export`, { headers: authHeaders() })
  if (!res.ok) throw new ApiError(res.status, await res.text())
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `fabops-report-${jobId}.md`
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 0)
}

/* ─── Seed ──────────────────────────────────────────────────────── */
// creates fake data for testing (we love fake data)
export function seedDemoData(jobId: number, signal?: AbortSignal) {
  return post<{ ok: boolean; frames: number; incidents: number }>(`/seed/demo/${jobId}`, undefined, signal)
}

// deletes EVERYTHING (no take backs)
export function clearAllData(signal?: AbortSignal) {
  return post<{ ok: boolean; message: string }>('/seed/clear', undefined, signal)
}
