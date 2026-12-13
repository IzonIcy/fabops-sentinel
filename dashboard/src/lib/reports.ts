import type { Incident, JobReport } from "@/types"

export interface ReportIncident {
  report: JobReport
  incident: Incident
  index: number
}

export function collectIncidents(reports: JobReport[]): ReportIncident[] {
  return reports.flatMap((report) =>
    report.incidents.map((incident, index) => ({ report, incident, index })),
  )
}
