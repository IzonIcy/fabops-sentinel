"""
yo this talks to chatgpt and asks it to look at pictures of 3d printers lol

so like, theres reference images in backend/reference_images/ that we send to the ai
so it knows what defects look like (spaghetti, warping, etc)
ngl this is the coolest part of the whole project fr fr
"""

import base64
import ipaddress
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from httpx import AsyncClient

# ---- Load .env as fallback (belt AND suspenders) ----
# main.py also loads .env, but this ensures vision.py always finds the key
# even when run in weird contexts or hot-reload edge cases.
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
    print(f"[vision] loaded .env from {_env_path}")
else:
    print(f"[vision] ⚠️  .env NOT FOUND at {_env_path}")

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_HOSTED_MODEL = "gpt-4o-mini"
DEFAULT_LOCAL_MODEL = "llava"

_LOOPBACK_NAMES = frozenset({"localhost", "localhost.localdomain", "ip6-localhost"})


@dataclass(frozen=True)
class VisionConfig:
    """Resolved provider settings. vision.py, main.py, and the eval script all
    read the endpoint from here instead of each calling getenv."""

    base_url: str
    model: str
    api_key: str | None
    is_local: bool

    @property
    def chat_completions_url(self) -> str:
        return f"{self.base_url}/chat/completions"


def _is_local_host(host: str) -> bool:
    """True when the endpoint is unreachable from outside this machine or the
    network it sits on. Covers loopback, private ranges, and single-label names
    such as the `ollama` service on a compose network."""
    normalized = host.strip("[]").lower()
    if not normalized:
        return False
    if normalized in _LOOPBACK_NAMES or normalized.endswith(".localhost"):
        return True
    if normalized.endswith(".local"):
        return True
    try:
        address = ipaddress.ip_address(normalized)
    except ValueError:
        # A name with no dot only resolves on a container network or a LAN.
        return "." not in normalized
    return address.is_loopback or address.is_unspecified or address.is_private


def _normalize_base_url(raw: str) -> str:
    candidate = raw.strip()
    parts = urlsplit(candidate)
    if not candidate or parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(
            f"Vision base URL {raw!r} is not a usable endpoint. Set OPENAI_BASE_URL "
            "to a full http(s) URL such as http://localhost:11434/v1."
        )
    return candidate.rstrip("/")


def resolve_vision_config(
    environ: Mapping[str, str] | None = None,
    *,
    base_url: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> VisionConfig:
    """Pick the effective provider. Explicit arguments beat the environment,
    which beats the defaults. A local endpoint falls back to a local model name
    because gpt-4o-mini does not exist on Ollama."""
    env = os.environ if environ is None else environ
    resolved_url = _normalize_base_url(
        base_url or env.get("OPENAI_BASE_URL") or DEFAULT_BASE_URL
    )
    is_local = _is_local_host(urlsplit(resolved_url).hostname or "")
    resolved_model = (
        model
        or env.get("OPENAI_MODEL")
        or (DEFAULT_LOCAL_MODEL if is_local else DEFAULT_HOSTED_MODEL)
    ).strip()
    if not resolved_model:
        raise ValueError(
            "Vision model name is empty. Set OPENAI_MODEL to a model the "
            "endpoint serves, such as 'llava' or 'gpt-4o-mini'."
        )
    return VisionConfig(
        base_url=resolved_url,
        model=resolved_model,
        api_key=api_key or env.get("OPENAI_API_KEY") or None,
        is_local=is_local,
    )


CONFIG = resolve_vision_config()

API_KEY = CONFIG.api_key
if API_KEY:
    print(f"[vision] OPENAI_API_KEY found ({len(API_KEY)} chars)")
elif CONFIG.is_local:
    print("[vision] OPENAI_API_KEY unset, local endpoint so no key is needed")
else:
    print("[vision] ⚠️  OPENAI_API_KEY is NOT SET, hosted analysis will fail!")

print(f"[vision] endpoint {CONFIG.chat_completions_url} model {CONFIG.model}")

# load reference images at startup (this took me like 4 tries omg)
REFERENCE_MANIFEST = "manifest.json"


@dataclass(frozen=True)
class ReferenceSet:
    """Encoded reference images for one machine type, plus the manifest slots
    whose files are not in the folder yet."""

    good: tuple[str, ...]
    defect: tuple[str, ...]
    missing: tuple[str, ...]


_EMPTY_REFERENCE_SET = ReferenceSet((), (), ())


def load_reference_sets(
    manifest_path: Path, image_dir: Path
) -> dict[str, ReferenceSet]:
    """Read the per-type manifest and encode the files that exist.

    A slot with no file is reported in `missing` and left out. It is never
    filled from another machine type's set, because a printer photo is not a
    laser or plotter reference.
    """
    try:
        manifest = json.loads(manifest_path.read_text())
    except FileNotFoundError:
        print(f"[vision] no reference manifest at {manifest_path}")
        return {}
    except (OSError, json.JSONDecodeError) as e:
        print(f"[vision] could not read {manifest_path.name}: {e}")
        return {}

    sets: dict[str, ReferenceSet] = {}
    for machine_type, roles in manifest.items():
        if not isinstance(roles, dict):
            print(f"[vision] skipping reference set {machine_type}: not an object")
            continue
        encoded: dict[str, tuple[str, ...]] = {}
        missing: list[str] = []
        for role in ("good", "defect"):
            images: list[str] = []
            for name in roles.get(role) or []:
                path = image_dir / name
                if not path.is_file():
                    missing.append(name)
                    continue
                try:
                    images.append(base64.b64encode(path.read_bytes()).decode("ascii"))
                except OSError as e:
                    print(f"[vision] skipping unreadable reference image {name}: {e}")
                    missing.append(name)
            encoded[role] = tuple(images)
        sets[machine_type] = ReferenceSet(
            good=encoded["good"],
            defect=encoded["defect"],
            missing=tuple(missing),
        )
    return sets


ref_dir = Path(__file__).parent.parent / "reference_images"
REFERENCE_SETS = load_reference_sets(ref_dir / REFERENCE_MANIFEST, ref_dir)
if REFERENCE_SETS:
    for _machine_type, _refs in REFERENCE_SETS.items():
        print(
            f"[vision] refs for {_machine_type}: "
            f"{len(_refs.good)} good + {len(_refs.defect)} defect "
            f"({len(_refs.missing)} slots waiting on a photo)"
        )

# Machine types the dashboard offers. The dashboard mirrors this list in
# src/lib/machine-types.ts, so add a type in both places.
MACHINE_TYPES = {
    "3d_printer": "3D Printer",
    "laser_cutter": "Laser Cutter",
    "cnc": "CNC Router",
    "plotter": "Pen Plotter",
    "camera": "Generic Camera",
}

# different prompts for different machines (lowkey the 3d printer one is the best)
PROMPTS = {
    "3d_printer": """
You are watching a 3D printer (no cap). Look at the print bed and nozzle area.
Compare the live image against the reference images above.

NORMAL: print is sticking to bed, layers look clean and even, good first layer adhesion.

WARNING - minor issues (kinda sus but not terrible):
- STRINGING: thin plastic strings/hairs between walls or on the print surface (looks like spiderwebs)
- WARPING: corners of the print lifting slightly off the bed (it's curling up like my toast)
- LAYER SHIFTING: layers slightly misaligned, rough surface texture
- BLOBBING: small blobs/zits on the surface (like acne but for printers lol)
- CRACKING: small cracks or delamination between layers

STOP - major failure (BRO SOMETHING IS ON FIRE):
- SPAGHETTI: extruder printing in mid-air with tangled plastic strings everywhere (yeet)
- OFF PLATFORM: print detached entirely from the bed and is being dragged around
- MAJOR LAYER SHIFT: layers shifted significantly, print is ruined (rip)
- NOZZLE CRASH: nozzle digging into the print (aggressive behavior fr fr)
""",
    "laser_cutter": """
You are watching a laser cutter. Look at the cutting area through the enclosure.
- NORMAL: clean cut, minimal smoke, material is correct
- WARNING: more smoke than usual, material starting to char too much, small flame (its alittle warm)
- STOP: large flame, lots of smoke, material on fire, wrong material (CALL THE FIRE DEPT)
""",
    "cnc": """
You are watching a CNC router or mill. Look at the cutting area and workpiece.
- NORMAL: clean cuts, workpiece is secure, chips are clearing
- WARNING: workpiece shifting, tool making rough noise (chatter), chips building up (thats not good lol)
- STOP: workpiece came loose, tool broken, zero position lost, crash (she's done for)
""",
    "plotter": """
You are watching a pen plotter. Look at the paper, the pen, and the carriage.
A plotter fails differently from a 3D printer, so judge the page, not a print bed.

NORMAL: pen lines are continuous and even, passes line up with each other, paper has not moved.

WARNING - minor issues (worth a look, not a ruined sheet yet):
- PEN SKIPPING: gaps or dry spots inside a stroke where the pen stops marking
- MISALIGNED LAYERS: later passes or colours offset from earlier ones, registration drifting
- PAPER SHIFT: the sheet creeping or rotating slightly between passes
- INK BLOBS: excess ink pooling at a corner or stroke start

STOP - major failure (the drawing is gone):
- NO MARK: the pen has stopped touching the paper entirely
- LAYERS BADLY MISALIGNED: passes offset far enough that the drawing is ruined
- PAPER SHIFTED OFF: the sheet has moved out of registration or off the bed
- PEN OR CARRIAGE JAM: the carriage has crashed, the pen is dragging or snapped
""",
    "camera": """
You are watching a machine through a fixed camera. Judge only what this frame shows.
- NORMAL: the machine is running, the workpiece is where it should be, no smoke, sparks, or loose material
- WARNING: unusual smoke, sparks, or debris, the workpiece shifting, or anything that looks off but has not failed yet
- STOP: fire, heavy smoke, a part thrown or fallen, a collision, or visible damage to the machine
""",
}


_SEVERITIES = ("high", "medium", "low")


def normalize_severity(value, default="low"):
    """Clamp the model's severity to the three the UI has styles for.

    The model answers in prose and has returned "critical" before, which left
    every severity-coloured element undefined on the dashboard.
    """
    text = str(value).strip().lower() if value is not None else ""
    return text if text in _SEVERITIES else default


def reference_set_for(machine_type):
    """Reference images for a machine type. Generic camera and unknown types
    use the 3D printer set, which is the only complete set in the repo."""
    return REFERENCE_SETS.get(
        machine_type, REFERENCE_SETS.get("3d_printer", _EMPTY_REFERENCE_SET)
    )


def prompt_for(machine_type):
    """The prompt for a machine type. An unknown type gets the 3D printer one,
    which is what this module did before the type list existed."""
    return PROMPTS.get(machine_type, PROMPTS["3d_printer"])


def build_analysis_content(machine_type, image_base64):
    """The user message: prompt, this type's reference images, then the frame.

    A type with no photos yet omits the reference sections instead of reusing
    another machine's images.
    """
    prompt = prompt_for(machine_type)

    system_prompt = f"""{prompt}

You MUST respond with ONLY valid JSON like this:
{{
    "status": "normal",
    "confidence": 0.95,
    "observation": "Print looks clean, good first layer adhesion",
    "probable_cause": null,
    "recommended_action": "No action needed, job is running fine",
    "severity": "low"
}}

Status can be: normal, warning, stop
Severity can be: low, medium, high
"""

    # (values are str OR nested dicts for image parts, hence the object value type)
    content: list[dict[str, object]] = [{"type": "text", "text": system_prompt}]
    refs = reference_set_for(machine_type)

    if refs.good:
        content.append({"type": "text", "text": "Reference images of GOOD results:"})
        for img in refs.good:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{img}",
                        "detail": "low",
                    },
                }
            )

    if refs.defect:
        content.append({"type": "text", "text": "Reference images of DEFECTS:"})
        for img in refs.defect:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{img}",
                        "detail": "low",
                    },
                }
            )

    if refs.good or refs.defect:
        content.append({"type": "text", "text": "Now analyze THIS live camera frame:"})

    content.append(
        {
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{image_base64}",
                "detail": "low",
            },
        }
    )
    return content


async def analyze_image(machine_type, image_base64, api_key=None, config=None):
    """
    sends the image to the configured vision model and gets back what it thinks
    (fingers crossed it works lol)
    """
    cfg = config or CONFIG
    key = api_key or cfg.api_key
    if not key and not cfg.is_local:
        return {
            "status": "unknown",
            "confidence": 0.0,
            "observation": "No API key found. Copy backend/.env.example to backend/.env and fill in your OPENAI_API_KEY, or point OPENAI_BASE_URL at a local endpoint.",
            "probable_cause": "OPENAI_API_KEY environment variable is missing or empty",
            "recommended_action": "Run 'cp .env.example .env' (Mac/Linux) or 'copy .env.example .env' (Windows) in the backend/ folder, then edit .env with your API key. Then restart the server.",
            "severity": "low",
        }

    content = build_analysis_content(machine_type, image_base64)

    # Ollama ignores the bearer token but still accepts the header, so only send
    # it when we actually have one.
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    try:
        async with AsyncClient(timeout=30) as client:
            response = await client.post(
                cfg.chat_completions_url,
                headers=headers,
                json={
                    "model": cfg.model,
                    "messages": [{"role": "user", "content": content}],
                    "max_tokens": 300,
                    "temperature": 0.3,
                },
            )
            response.raise_for_status()
            data = response.json()
            raw_content = data["choices"][0]["message"]["content"]

            try:
                result = json.loads(raw_content)
            except json.JSONDecodeError:
                if "```" in raw_content:
                    parts = raw_content.split("```")
                    json_part = parts[1]
                    json_part = json_part.removeprefix("json")
                    result = json.loads(json_part)
                else:
                    print("couldnt parse ai response:", raw_content)
                    raise

            return {
                "status": result.get("status", "unknown"),
                "confidence": result.get("confidence", 0.0),
                "observation": result.get("observation", ""),
                "probable_cause": result.get("probable_cause"),
                "recommended_action": result.get("recommended_action", ""),
                "severity": normalize_severity(result.get("severity")),
            }

    except Exception as e:  # noqa: BLE001 - an unreachable model returns a result, not a crash
        print(f"ai analysis failed (bro what did u do): {e}")
        return {
            "status": "unknown",
            "confidence": 0.0,
            "observation": f"AI analysis failed: {e!s} (ngl this is kinda embarrasing)",
            "probable_cause": None,
            "recommended_action": "Check your API key and internet. Or yell at the printer idk.",
            "severity": "low",
        }
