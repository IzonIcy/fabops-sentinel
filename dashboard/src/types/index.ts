// these are the types lol
// dont judge my types they work fr fr

export interface Machine {
  id: number
  name: string
  machine_type: string
  device_id: string | null
  status: string
  created_at: string
}

export interface Job {
  id: number
  machine_id: number
  job_name: string
  // TODO: make this nullable? idk
  material: string | null
  estimated_duration: number | null
  status: string
  created_at: string
  completed_at: string | null
}

// a single frame from the camera lol
export interface Frame {
  id: number
  job_id: number
  status: string
  confidence: number | null
  observation: string | null
  probable_cause: string | null
  recommended_action: string | null
  severity: string | null
  created_at: string
}

// something went wrong 💀
export interface Incident {
  title: string
  description: string
  root_cause: string | null
  recommended_action: string | null
  severity: string
}

// what the AI saw (spooky)
export interface Observation {
  time: string
  status: string
  observation: string | null
  probable_cause: string | null
  recommended_action: string | null
  severity: string | null
}

// the whole report thingy (big boi)
export interface JobReport {
  job_id: number
  job_name: string
  machine_name: string
  machine_type: string
  material: string | null
  job_status: string
  worst_status: string
  severity: string
  duration: string
  total_frames: number
  normal_frames: number
  warning_frames: number
  stop_frames: number
  observations: Observation[]
  incidents: Incident[]
}

// ui types for the frontend ngl

export type SeverityLevel = "high" | "medium" | "low"

// stuff that happened recently
export interface ActivityItem {
  id: string
  time: string
  title: string
  severity: SeverityLevel
  status: string
  machine?: string
}
