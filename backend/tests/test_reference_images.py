"""per-machine reference sets: the manifest, the loader, and what gets sent"""

import base64
import json
from pathlib import Path

from services import vision

REFERENCE_DIR = Path(vision.__file__).parent.parent / "reference_images"


def _manifest() -> dict:
    return json.loads((REFERENCE_DIR / "manifest.json").read_text())


def test_manifest_has_four_good_and_eight_defect_slots_per_type():
    manifest = _manifest()

    assert set(manifest) == {"3d_printer", "laser_cutter", "cnc", "plotter"}
    for machine_type, roles in manifest.items():
        assert len(roles["good"]) == 4, machine_type
        assert len(roles["defect"]) == 8, machine_type
        names = roles["good"] + roles["defect"]
        assert len(names) == len(set(names)), machine_type


def test_3d_printer_keeps_the_stock_twelve():
    refs = vision.REFERENCE_SETS["3d_printer"]

    assert len(refs.good) == 4
    assert len(refs.defect) == 8
    assert refs.missing == ()


def test_missing_slots_are_reported_not_filled_from_another_type(tmp_path):
    image_dir = tmp_path / "reference_images"
    image_dir.mkdir()
    (image_dir / "good_a.jpg").write_bytes(b"good-photo")
    manifest = {
        "plotter": {
            "good": ["good_a.jpg", "good_b.jpg"],
            "defect": ["defect_a.jpg"],
        }
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))

    refs = vision.load_reference_sets(manifest_path, image_dir)["plotter"]

    assert len(refs.good) == 1
    assert base64.b64decode(refs.good[0]) == b"good-photo"
    assert refs.defect == ()
    assert set(refs.missing) == {"good_b.jpg", "defect_a.jpg"}


def test_missing_manifest_is_not_fatal(tmp_path):
    assert vision.load_reference_sets(tmp_path / "absent.json", tmp_path) == {}


def test_reference_set_is_chosen_per_machine_type(monkeypatch):
    fake_sets = {
        "3d_printer": vision.ReferenceSet(("printer-good",), ("printer-bad",), ()),
        "plotter": vision.ReferenceSet(("plotter-good",), ("plotter-bad",), ()),
    }
    monkeypatch.setattr(vision, "REFERENCE_SETS", fake_sets)

    content = vision.build_analysis_content("plotter", "live-frame")
    urls = [
        part["image_url"]["url"] for part in content if part["type"] == "image_url"
    ]

    assert urls == [
        "data:image/jpeg;base64,plotter-good",
        "data:image/jpeg;base64,plotter-bad",
        "data:image/jpeg;base64,live-frame",
    ]


def test_empty_reference_set_omits_the_reference_sections(monkeypatch):
    fake_sets = {"plotter": vision.ReferenceSet((), (), ("missing.jpg",))}
    monkeypatch.setattr(vision, "REFERENCE_SETS", fake_sets)

    content = vision.build_analysis_content("plotter", "live-frame")
    texts = [part["text"] for part in content if part["type"] == "text"]
    urls = [
        part["image_url"]["url"] for part in content if part["type"] == "image_url"
    ]

    assert not any("Reference images" in text for text in texts)
    assert not any("Now analyze THIS" in text for text in texts)
    assert urls == ["data:image/jpeg;base64,live-frame"]


def test_camera_and_unknown_types_fall_back_to_the_printer_set():
    assert vision.reference_set_for("camera") is vision.reference_set_for("3d_printer")
    assert vision.reference_set_for("mystery") is vision.reference_set_for("3d_printer")
