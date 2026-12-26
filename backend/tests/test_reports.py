"""tests for the report list endpoint"""

from database.db import get_connection


def _create_job(client, name, status, frames, created_at):
    machine = client.post(
        "/api/machines",
        json={"name": f"{name} Cam", "machine_type": "3d_printer"},
    ).json()
    job = client.post(
        "/api/jobs",
        json={
            "machine_id": machine["id"],
            "job_name": name,
            "material": "PLA",
            "estimated_duration": 42,
        },
    ).json()
    conn = get_connection()
    for index, frame in enumerate(frames):
        conn.execute(
            """INSERT INTO frames
               (job_id, status, confidence, observation, probable_cause,
                recommended_action, severity, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                job["id"],
                frame["status"],
                0.9,
                frame.get("observation"),
                frame.get("probable_cause"),
                frame.get("recommended_action"),
                frame.get("severity"),
                f"2026-01-01 00:00:{index:02d}",
            ),
        )
    conn.execute("UPDATE jobs SET created_at = ? WHERE id = ?", (created_at, job["id"]))
    conn.commit()
    conn.close()
    if status != "running":
        res = client.patch(f"/api/jobs/{job['id']}/status?status={status}")
        assert res.status_code == 200
    return job["id"]


def test_list_reports_matches_single_reports(client):
    heavy_id = _create_job(
        client,
        "Heavy Job",
        "completed",
        [
            {"status": "normal", "observation": "ok", "severity": "low"},
            {
                "status": "warning",
                "observation": "w1",
                "probable_cause": "c1",
                "recommended_action": "a1",
                "severity": "low",
            },
            {
                "status": "warning",
                "observation": "w2",
                "probable_cause": "c2",
                "recommended_action": "a2",
                "severity": "medium",
            },
            {
                "status": "stop",
                "observation": "s1",
                "probable_cause": "c3",
                "recommended_action": "a3",
                "severity": "high",
            },
            {
                "status": "warning",
                "observation": "w3",
                "probable_cause": "c4",
                "recommended_action": "a4",
                "severity": "medium",
            },
            {
                "status": "stop",
                "observation": "s2",
                "probable_cause": None,
                "recommended_action": None,
                "severity": "high",
            },
            {"status": "normal", "observation": "ok2", "severity": "low"},
        ],
        "2026-01-01 00:00:00",
    )
    clean_id = _create_job(
        client,
        "Clean Job",
        "failed",
        [{"status": "normal", "observation": "fine", "severity": "low"}],
        "2026-01-02 00:00:00",
    )
    empty_id = _create_job(client, "Empty Job", "completed", [], "2026-01-03 00:00:00")
    running_id = _create_job(
        client,
        "Running Job",
        "running",
        [{"status": "stop", "observation": "still going", "severity": "high"}],
        "2026-01-04 00:00:00",
    )

    res = client.get("/api/reports")
    assert res.status_code == 200
    reports = res.json()
    by_id = {report["job_id"]: report for report in reports}

    assert running_id not in by_id
    assert [
        report["job_id"]
        for report in reports
        if report["job_id"] in {heavy_id, clean_id, empty_id}
    ] == [empty_id, clean_id, heavy_id]

    for job_id in (heavy_id, clean_id, empty_id):
        single = client.get(f"/api/reports/{job_id}")
        assert single.status_code == 200
        assert by_id[job_id] == single.json()

    heavy = by_id[heavy_id]
    assert heavy["total_frames"] == 7
    assert heavy["normal_frames"] == 2
    assert heavy["warning_frames"] == 3
    assert heavy["stop_frames"] == 2
    assert heavy["worst_status"] == "stop"
    assert heavy["severity"] == "high"
    assert [obs["observation"] for obs in heavy["observations"]] == [
        "w1",
        "w2",
        "s1",
        "w3",
        "s2",
    ]
    assert heavy["incidents"] == [
        {
            "title": "STOP on Heavy Job Cam",
            "description": "s2",
            "root_cause": "Unknown cause (probably user error lol)",
            "recommended_action": "Go check the machine (like asap fr fr)",
            "severity": "high",
        }
    ]

    clean = by_id[clean_id]
    assert clean["worst_status"] == "normal"
    assert clean["severity"] == "low"
    assert clean["observations"] == []
    assert clean["incidents"] == []

    empty = by_id[empty_id]
    assert empty["total_frames"] == 0
    assert empty["duration"] == "42 min"
    assert empty["observations"] == []
    assert empty["incidents"] == []


def test_list_reports_keeps_id_order_for_tied_created_at(client):
    first = _create_job(
        client,
        "Tie One",
        "completed",
        [{"status": "normal", "observation": "ok", "severity": "low"}],
        "2026-02-01 00:00:00",
    )
    second = _create_job(
        client,
        "Tie Two",
        "failed",
        [{"status": "normal", "observation": "ok", "severity": "low"}],
        "2026-02-01 00:00:00",
    )
    third = _create_job(
        client,
        "Tie Three",
        "completed",
        [{"status": "normal", "observation": "ok", "severity": "low"}],
        "2026-02-01 00:00:00",
    )

    reports = client.get("/api/reports").json()
    tied = [r["job_id"] for r in reports if r["job_id"] in {first, second, third}]
    assert tied == [first, second, third]
