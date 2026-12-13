# Reference images

`manifest.json` lists the reference slots for each machine type: four good and
eight defect. `services/vision.py` loads the slots at startup and attaches only
that type's images to an analysis.

The 3D printer slots are the twelve stock photos that were already here. The
laser cutter, CNC, and plotter slots have no photo yet, so those analyses run on
the prompt alone instead of borrowing printer photos.

To fill a slot, drop a photo in this folder with the exact filename below and
restart the backend. Missing slots are listed at startup and in the
`reference_images` field of `GET /api/debug/env`. No code change is needed.

## Files Ryan needs to provide

### Laser cutter

| Slot | Filename | What the photo should show |
| --- | --- | --- |
| good | `laser_cutter_good_1_clean_plywood_cut.jpg` | clean cut through plywood: straight kerf, light edges, no char |
| good | `laser_cutter_good_2_clean_acrylic_edge.jpg` | cut acrylic with a clear edge and no melted lip |
| good | `laser_cutter_good_3_engraved_panel.jpg` | evenly engraved panel, consistent depth and contrast |
| good | `laser_cutter_good_4_metal_marking.jpg` | marked metal with a clean line and no scorching around it |
| defect | `laser_cutter_defect_1_edge_burn.jpg` | brown or black burned edge along a cut |
| defect | `laser_cutter_defect_2_incomplete_cut.jpg` | a cut that stops short or does not go through |
| defect | `laser_cutter_defect_3_charred_surface.jpg` | large charred patch on the face of the material |
| defect | `laser_cutter_defect_4_heavy_smoke.jpg` | noticeably more smoke than a normal cut |
| defect | `laser_cutter_defect_5_open_flame.jpg` | visible flame at the cut, the stop case |
| defect | `laser_cutter_defect_6_material_shift.jpg` | the sheet has moved and later cuts are offset |
| defect | `laser_cutter_defect_7_wrong_focus.jpg` | a wide, ragged kerf from a focus error |
| defect | `laser_cutter_defect_8_melted_edge.jpg` | melted or bubbled edge, typical on acrylic |

### CNC

| Slot | Filename | What the photo should show |
| --- | --- | --- |
| good | `cnc_good_1_clean_pocket.jpg` | clean pocket with even walls and floor |
| good | `cnc_good_2_clean_edge_finish.jpg` | clean profile cut with no tear-out |
| good | `cnc_good_3_chips_clearing.jpg` | chips clearing from the cut instead of packing |
| good | `cnc_good_4_secure_clamping.jpg` | workpiece held flat and secure on the bed |
| defect | `cnc_defect_1_chatter_marks.jpg` | regular ridges or chatter marks on a wall |
| defect | `cnc_defect_2_broken_tool.jpg` | a snapped or missing cutter, the stop case |
| defect | `cnc_defect_3_workpiece_shift.jpg` | the workpiece has moved off its clamp position |
| defect | `cnc_defect_4_burn_marks.jpg` | scorched wood around the cut |
| defect | `cnc_defect_5_chip_packing.jpg` | chips packed into a pocket and rubbing |
| defect | `cnc_defect_6_tool_rubbing.jpg` | the tool rubbing without cutting, bright marks on the material |
| defect | `cnc_defect_7_melted_plastic.jpg` | gummy or melted plastic around the cutter |
| defect | `cnc_defect_8_crash_damage.jpg` | a crash: tool into the bed, clamp, or fixture |

### Pen plotter

| Slot | Filename | What the photo should show |
| --- | --- | --- |
| good | `plotter_good_1_continuous_lines.jpg` | a full stroke with no gaps |
| good | `plotter_good_2_aligned_passes.jpg` | two passes or colours sitting exactly on registration |
| good | `plotter_good_3_registered_paper.jpg` | paper square to the bed with the drawing inside the margins |
| good | `plotter_good_4_clean_fill.jpg` | an evenly filled area with no streaks |
| defect | `plotter_defect_1_pen_skipping.jpg` | gaps or dry spots inside a stroke |
| defect | `plotter_defect_2_misaligned_layers.jpg` | later passes offset from earlier ones |
| defect | `plotter_defect_3_paper_shift.jpg` | the sheet rotated or crept between passes |
| defect | `plotter_defect_4_dry_pen.jpg` | the pen leaving no mark at all, the stop case |
| defect | `plotter_defect_5_ink_blob.jpg` | ink pooled at a corner or stroke start |
| defect | `plotter_defect_6_pen_drag.jpg` | the pen dragging a wet line across the sheet |
| defect | `plotter_defect_7_off_page.jpg` | the drawing running off the sheet |
| defect | `plotter_defect_8_torn_paper.jpg` | torn or jammed paper under the carriage |

## Generic camera

The `camera` type has no set of its own. It falls back to the 3D printer set,
which is what every analysis used before the per-type manifest.

## Adding a type

Add the type to `MACHINE_TYPES` in `services/vision.py`, mirror it in
`dashboard/src/lib/machine-types.ts`, then add a good and defect list to
`manifest.json`.
