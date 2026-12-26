"""
this file makes incident reports from all the frame data
it looks at all the AI observations and summarizes them
kinda like how datadog does postmortems i guess (but worse lol)
"""

from database.db import get_connection


def _text(value):
    """One line of report text, or a marker when the field is empty."""
    if value is None:
        return "Not recorded"
    text = " ".join(str(value).split())
    return text or "Not recorded"


def _cell(value):
    """A Markdown table cell. Pipes would split the row."""
    return _text(value).replace("|", "\\|")


def render_report_markdown(report):
    """Render the report dict as the file the dashboard downloads.

    This reads the same dict the API returns, so a new field only has to be
    added to generate_incident_report to show up here.
    """
    lines = [
        f"# FabOps report: {_text(report['job_name'])}",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Job | {_cell(report['job_name'])} |",
        f"| Job ID | {_cell(report['job_id'])} |",
        f"| Machine | {_cell(report['machine_name'])} ({_cell(report['machine_type'])}) |",
        f"| Material | {_cell(report['material'])} |",
        f"| Job status | {_cell(report['job_status'])} |",
        f"| Worst status | {_cell(report['worst_status'])} |",
        f"| Severity | {_cell(report['severity'])} |",
        f"| Duration | {_cell(report['duration'])} |",
        (
            "| Frames analyzed | "
            f"{_cell(report['total_frames'])} "
            f"(normal {_cell(report['normal_frames'])}, "
            f"warning {_cell(report['warning_frames'])}, "
            f"stop {_cell(report['stop_frames'])}) |"
        ),
        "",
        "## Incidents",
        "",
    ]

    if report["incidents"]:
        for incident in report["incidents"]:
            lines.extend(
                [
                    f"### {_text(incident['title'])}",
                    "",
                    _text(incident["description"]),
                    "",
                    f"- Severity: {_text(incident['severity'])}",
                    f"- Root cause: {_text(incident['root_cause'])}",
                    f"- Recommended action: {_text(incident['recommended_action'])}",
                    "",
                ]
            )
    else:
        lines.extend(["_No incidents were recorded for this job._", ""])

    lines.extend(["## Observations", ""])
    if report["observations"]:
        for index, observation in enumerate(report["observations"], start=1):
            lines.extend(
                [
                    (
                        f"### {index}. {_text(observation['status']).upper()} at "
                        f"{_text(observation['time'])} "
                        f"(severity: {_text(observation['severity'])})"
                    ),
                    "",
                    f"- Observation: {_text(observation['observation'])}",
                    f"- Probable cause: {_text(observation['probable_cause'])}",
                    f"- Recommended action: {_text(observation['recommended_action'])}",
                    "",
                ]
            )
    else:
        lines.extend(["_No warning or stop frames were recorded for this job._", ""])

    return "\n".join(lines)


def _build_report(
    job, total_frames, normal_frames, warning_frames, stop_frames, bad_frames
):
    """Build one report dict from job info, frame counts, and bad frames."""
    if stop_frames > 0:
        worst_status = "stop"
    elif warning_frames > 0:
        worst_status = "warning"
    else:
        worst_status = "normal"

    if stop_frames > 0:
        severity = "high"
    elif warning_frames > 2:
        severity = "medium"
    else:
        severity = "low"

    report = {
        "job_id": job["id"],
        "job_name": job["job_name"],
        "machine_name": job["machine_name"],
        "machine_type": job["machine_type"],
        "material": job["material"],
        "job_status": job["status"],
        "worst_status": worst_status,
        "severity": severity,
        "duration": f"{job['estimated_duration']} min"
        if job["estimated_duration"]
        else "Unknown",
        "total_frames": total_frames,
        "normal_frames": normal_frames,
        "warning_frames": warning_frames,
        "stop_frames": stop_frames,
        "incidents": [],
        "observations": [],
    }

    for f in bad_frames[:5]:
        report["observations"].append(
            {
                "time": f["created_at"],
                "status": f["status"],
                "observation": f["observation"],
                "probable_cause": f["probable_cause"],
                "recommended_action": f["recommended_action"],
                "severity": f["severity"],
            }
        )

    if worst_status in ("warning", "stop") and bad_frames:
        last_bad = bad_frames[-1]
        report["incidents"].append(
            {
                "title": f"{worst_status.upper()} on {job['machine_name']}",
                "description": last_bad["observation"]
                or "Something went wrong (idk what)",
                "root_cause": last_bad["probable_cause"]
                or "Unknown cause (probably user error lol)",
                "recommended_action": last_bad["recommended_action"]
                or "Go check the machine (like asap fr fr)",
                "severity": last_bad["severity"],
            }
        )

    return report


def generate_incident_report(job_id):
    """
    takes a job id and makes a report with all the AI observations
    returns a dict with the report data (or None if job is gone fr fr)
    """
    conn = get_connection()

    # Get the job and machine info together (SQL JOIN goes brrr)
    job = conn.execute(
        """
        SELECT j.*, m.name as machine_name, m.machine_type
        FROM jobs j
        JOIN machines m ON j.machine_id = m.id
        WHERE j.id = ?
    """,
        (job_id,),
    ).fetchone()

    if not job:
        conn.close()
        return None  # job is like... gone? wierd

    # Get all the frames (AI observations) for this job
    frames = conn.execute(
        """
        SELECT * FROM frames
        WHERE job_id = ?
        ORDER BY created_at ASC, id ASC
    """,
        (job_id,),
    ).fetchall()

    conn.close()

    statuses = [f["status"] for f in frames]
    bad_frames = [f for f in frames if f["status"] in ("warning", "stop")]
    return _build_report(
        job,
        total_frames=len(frames),
        normal_frames=statuses.count("normal"),
        warning_frames=statuses.count("warning"),
        stop_frames=statuses.count("stop"),
        bad_frames=bad_frames,
    )


def list_incident_reports():
    """Build reports for every completed/failed job in two queries."""
    conn = get_connection()
    try:
        job_rows = conn.execute(
            """
            SELECT j.id, j.job_name, j.material, j.status, j.estimated_duration,
                   m.name AS machine_name, m.machine_type,
                   COUNT(f.id) AS total_frames,
                   COALESCE(SUM(CASE WHEN f.status = 'normal' THEN 1 ELSE 0 END), 0) AS normal_frames,
                   COALESCE(SUM(CASE WHEN f.status = 'warning' THEN 1 ELSE 0 END), 0) AS warning_frames,
                   COALESCE(SUM(CASE WHEN f.status = 'stop' THEN 1 ELSE 0 END), 0) AS stop_frames
            FROM jobs j
            JOIN machines m ON j.machine_id = m.id
            LEFT JOIN frames f ON f.job_id = j.id
            WHERE j.status IN ('completed', 'failed')
            GROUP BY j.id
            ORDER BY j.created_at DESC, j.id ASC
            """
        ).fetchall()
        bad_rows = conn.execute(
            """
            SELECT f.job_id, f.created_at, f.status, f.observation, f.probable_cause,
                   f.recommended_action, f.severity
            FROM frames f
            JOIN jobs j ON f.job_id = j.id
            WHERE j.status IN ('completed', 'failed') AND f.status IN ('warning', 'stop')
            ORDER BY f.job_id ASC, f.created_at ASC, f.id ASC
            """
        ).fetchall()
    finally:
        conn.close()

    bad_by_job = {}
    for row in bad_rows:
        bad_by_job.setdefault(row["job_id"], []).append(row)

    return [
        _build_report(
            job,
            total_frames=job["total_frames"],
            normal_frames=job["normal_frames"],
            warning_frames=job["warning_frames"],
            stop_frames=job["stop_frames"],
            bad_frames=bad_by_job.get(job["id"], []),
        )
        for job in job_rows
    ]
