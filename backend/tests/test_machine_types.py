"""the machine type list, its prompts, and the update route"""

from services.vision import MACHINE_TYPES, PROMPTS, prompt_for


def test_plotter_is_an_offered_machine_type():
    assert MACHINE_TYPES["plotter"] == "Pen Plotter"


def test_every_offered_type_has_its_own_prompt():
    """A type the dashboard offers must not silently borrow another prompt."""
    assert set(MACHINE_TYPES) == set(PROMPTS)


def test_plotter_prompt_names_plotter_failure_modes():
    prompt = prompt_for("plotter").lower()
    for phrase in ("pen skipping", "misaligned", "paper shift"):
        assert phrase in prompt


def test_plotter_prompt_judges_its_own_failure_modes_not_warping():
    prompt = prompt_for("plotter").lower()
    assert "warping" not in prompt
    assert "spaghetti" not in prompt


def test_unknown_type_falls_back_to_the_printer_prompt():
    assert prompt_for("mystery_machine") == PROMPTS["3d_printer"]


def _create(client, machine_type: str):
    return client.post(
        "/api/machines",
        json={"name": f"Type {machine_type}", "machine_type": machine_type},
    )


def test_create_machine_takes_a_plotter(client):
    res = _create(client, "plotter")

    assert res.status_code == 200
    assert res.json()["machine_type"] == "plotter"


def test_create_machine_refuses_an_unknown_type(client):
    res = _create(client, "laser_engraver")

    assert res.status_code == 400
    assert "machine_type" in res.json()["detail"]


def test_update_machine_type(client):
    machine_id = _create(client, "camera").json()["id"]

    res = client.patch(f"/api/machines/{machine_id}/type?machine_type=plotter")

    assert res.status_code == 200
    assert res.json()["machine_type"] == "plotter"
    assert client.get(f"/api/machines/{machine_id}").json()["machine_type"] == "plotter"


def test_update_machine_type_refuses_an_unknown_type(client):
    machine_id = _create(client, "camera").json()["id"]

    res = client.patch(f"/api/machines/{machine_id}/type?machine_type=laser_engraver")

    assert res.status_code == 400


def test_update_machine_type_404s_for_a_missing_machine(client):
    res = client.patch("/api/machines/99999/type?machine_type=plotter")

    assert res.status_code == 404
