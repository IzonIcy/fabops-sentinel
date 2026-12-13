# Vision eval results

`scripts/eval_vision.py` scores the shipped vision call against the labelled frames in `backend/eval/labels.tsv`. Twelve frames, all of `backend/reference_images/`, labelled `normal` or `defect` from the filename tokens. A run sends each frame through `services.vision.analyze_image`, the same function the backend calls for a live camera frame.

## Baseline

The first baseline is Apple's on-device Foundation Model, run on macOS 27.3 at commit `e07ae10`. The framework ships no HTTP server, so a local bridge exposed it as an OpenAI-compatible endpoint; nothing in the repository depends on that bridge.

| Date | Endpoint | Model | Frames | Accuracy | Notes |
|---|---|---|---|---|---|
| 2026-12-09 | local bridge to the on-device model | apple-foundation-model | 12 | 10/12 (83.3%) | 4/4 normal, 6/8 defect. Both misses are labelled spaghetti frames the model called normal. |
| 2026-12-13 | local bridge to the on-device model | apple-foundation-model | 12 | 9/12 (75.0%) | 2/4 normal, 7/8 defect. Both normal misses called layer shifting at 0.88 and 0.92; the defect miss is a spaghetti frame called normal at 0.98. Run after the prompt gained a plotter and a camera variant, so it is not a like-for-like comparison with the row above. |

The two misses are the frames where the defect is a string of extruded plastic rather than a shape the model reads as broken. The average confidence on those two answers was 0.98, so the model was not uncertain, it was wrong.

The second run moved one point the other way. Every frame the first run missed but the second caught was a defect, and the two frames it lost were both healthy parts it described as "layers slightly misaligned, rough surface texture", which is the WARNING layer-shifting entry. Read that as the prompt being read too eagerly on healthy prints rather than the model seeing something real: the two answered frames are `017_extrusor_part.jpg` and `037_extrusor_part.jpg`, and their labels say normal. The prompt changed between the rows (a plotter prompt, a camera prompt, and "GOOD results" replacing "GOOD prints"), so the direction of the difference is suggestive, not proven, and the run-to-run noise on 12 frames is one frame.


## Record a baseline

Start an endpoint, then run the harness. With Docker:

```sh
docker compose up -d ollama
docker compose exec ollama ollama pull llava
backend/.venv/bin/python scripts/eval_vision.py \
  --base-url http://localhost:11434/v1 --model llava
```

Without Docker, on a machine with the Ollama binary:

```sh
ollama serve &
ollama pull llava
backend/.venv/bin/python scripts/eval_vision.py \
  --base-url http://localhost:11434/v1 --model llava
```

Check the endpoint answers before a full run with:

```sh
backend/.venv/bin/python scripts/eval_vision.py --check \
  --base-url http://localhost:11434/v1 --model llava
```

Copy the printed `accuracy:` line into the table above with the date, endpoint, and model. One row per prompt or model change is enough to see whether a change helped.

## What the number means

- A frame counts as correct when a `normal` verdict matches a `normal` label, or when `warning` or `stop` matches a `defect` label. `unknown` always counts as wrong, so a broken endpoint cannot score.
- Severity is not scored. The filenames do not say whether a failed print is a warning or a stop, so only normal versus defect is measured.
- The frame under test is also a member of the reference set the prompt attaches, so the score describes the prompt as shipped, not a holdout. Treat small differences between two runs as noise until they repeat.
- The harness exits 1 when any frame comes back `unknown`, because a run with failed calls is not a measurement.
