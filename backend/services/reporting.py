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
        ORDER BY created_at ASC
    """,
        (job_id,),
    ).fetchall()

    conn.close()

    # Count how many of each type (nerd stats lol)
    statuses = [f["status"] for f in frames]
    normal_count = statuses.count("normal")
    warning_count = statuses.count("warning")
    stop_count = statuses.count("stop")

    # what was the worst thing that happened? (drama meter)
    if stop_count > 0:
        worst_status = "stop"
    elif warning_count > 0:
        worst_status = "warning"
    else:
        worst_status = "normal"

    # Get the bad frames (warnings and stops) - the ones that ruined the print lol
    bad_frames = [f for f in frames if f["status"] in ("warning", "stop")]

    # Figure out the severity based on how bad it got
    if stop_count > 0:
        severity = "high"  # bro it ded
    elif warning_count > 2:
        severity = "medium"  # not great not terrible
    else:
        severity = "low"

    # Build the report (this is the big one fr fr)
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
        "total_frames": len(frames),
        "normal_frames": normal_count,
        "warning_frames": warning_count,
        "stop_frames": stop_count,
        "incidents": [],
        "observations": [],
    }

    # Add observations from the bad frames (max 5 so its not too long)
    for f in bad_frames[:5]:  # no one wants to read 50 observations lol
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

    # Create an incident summary if something went wrong
    if worst_status in ("warning", "stop") and bad_frames:
        last_bad = bad_frames[
            -1
        ]  # the most recent bad frame (the final nail in the coffin)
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
