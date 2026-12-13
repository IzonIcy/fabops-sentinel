// Mirrors MACHINE_TYPES in backend/services/vision.py, which picks the prompt
// and reference images for each type. Add a type in both places.

export const MACHINE_TYPES = [
  { value: "3d_printer", label: "3D Printer" },
  { value: "laser_cutter", label: "Laser Cutter" },
  { value: "cnc", label: "CNC Router" },
  { value: "plotter", label: "Pen Plotter" },
  { value: "camera", label: "Generic Camera" },
] as const

export type MachineType = (typeof MACHINE_TYPES)[number]["value"]

export function machineTypeLabel(value: string): string {
  return MACHINE_TYPES.find((type) => type.value === value)?.label ?? value
}
