"""tests for the Markdown report export"""

from services.reporting import render_report_markdown


def _report(**overrides):
    report = {
        "job_id": 7,
        "job_name": "Benchy | v2",
        "machine_name": "Ender 3",
        "machine_type": "3d_printer",
        "material": None,
        "job_status": "failed",
        "worst_status": "stop",
        "severity": "high",
        "duration": "42 min",
        "total_frames": 9,
        "normal_frames": 6,
        "warning_frames": 2,
        "stop_frames": 1,
        "incidents": [
            {
                "title": "STOP on Ender 3",
                "description": "spaghetti everywhere",
                "root_cause": None,
                "recommended_action": "stop the job and clean the bed",
                "severity": "high",
            }
        ],
        "observations": [
            {
                "time": "2026-01-02 03:04:05",
                "status": "stop",
                "observation": "print detached from the bed",
                "probable_cause": None,
                "recommended_action": "stop it",
                "severity": "high",
            }
        ],
    }
    report.update(overrides)
    return report


def test_renderer_reads_the_existing_report_shape():
    markdown = render_report_markdown(_report())

    assert markdown.startswith("# FabOps report: Benchy | v2")
    assert "| Job | Benchy \\| v2 |" in markdown
    assert "| Machine | Ender 3 (3d_printer) |" in markdown
    assert "| Material | Not recorded |" in markdown
    assert "| Frames analyzed | 9 (normal 6, warning 2, stop 1) |" in markdown
    assert "### STOP on Ender 3" in markdown
    assert "- Root cause: Not recorded" in markdown
    assert "### 1. STOP at 2026-01-02 03:04:05 (severity: high)" in markdown
    assert "- Observation: print detached from the bed" in markdown


def test_renderer_marks_empty_sections():
    markdown = render_report_markdown(_report(incidents=[], observations=[]))

    assert "_No incidents were recorded for this job._" in markdown
    assert "_No warning or stop frames were recorded for this job._" in markdown


def test_export_returns_a_markdown_attachment(client):
    machine = client.post(
        "/api/machines", json={"name": "Seed Printer", "machine_type": "3d_printer"}
    ).json()
    job = client.post(
        "/api/jobs",
        json={"machine_id": machine["id"], "job_name": "Seed Job", "material": "PLA"},
    ).json()
    client.post(f"/api/seed/demo/{job['id']}")

    res = client.get(f"/api/reports/{job['id']}/export")

    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/markdown")
    assert (
        res.headers["content-disposition"]
        == f'attachment; filename="fabops-report-{job["id"]}.md"'
    )
    body = res.text
    assert "# FabOps report: Seed Job" in body
    assert "Seed Printer" in body
    assert "## Incidents" in body
    assert "- Severity: high" in body
    assert "## Observations" in body
    assert "detached from the bed" in body


def test_export_404s_for_a_missing_job(client):
    res = client.get("/api/reports/99999/export")

    assert res.status_code == 404
