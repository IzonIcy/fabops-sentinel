"""routes for the incident reports - post job summaries (the aftermath)"""

from database.db import get_connection
from fastapi import APIRouter, HTTPException, Response
from services.reporting import generate_incident_report, render_report_markdown

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/{job_id}/export")
def export_job_report(job_id: int):
    """download the report as a Markdown file you can hand someone"""
    report = generate_incident_report(job_id)
    if not report:
        raise HTTPException(
            status_code=404, detail="couldnt find that job (nothing to export)"
        )
    return Response(
        content=render_report_markdown(report),
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="fabops-report-{job_id}.md"'
        },
    )


@router.get("/{job_id}")
def get_job_report(job_id: int):
    """get a full report for a specific job (did it survive??)"""
    report = generate_incident_report(job_id)
    if not report:
        raise HTTPException(
            status_code=404, detail="couldnt find that job (ur lost bro)"
        )
    return report


@router.get("")
def list_reports():
    """get reports for all completed/failed jobs (for the reports page)"""
    conn = get_connection()
    jobs = conn.execute(
        "SELECT id FROM jobs WHERE status IN ('completed', 'failed') ORDER BY created_at DESC"
    ).fetchall()
    conn.close()

    reports = []
    for job in jobs:
        report = generate_incident_report(job["id"])
        if report:
            reports.append(report)

    return reports
