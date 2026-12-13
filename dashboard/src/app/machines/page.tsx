"use client"

import { useState, useEffect } from "react"
import { useRouter } from "next/navigation"
import { motion } from "framer-motion"
import {
  Camera,
  Monitor,
  AlertCircle,
  RefreshCw,
  Eye,
} from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { StatePanel } from "@/components/dashboard/state-panel"
import { containerVariants, itemVariants } from "@/lib/motion"
import { MACHINE_TYPES, machineTypeLabel } from "@/lib/machine-types"
import * as api from "@/lib/api"

interface DetectedCam {
  deviceId: string
  label: string
}

type PageState = "loading" | "permission" | "list" | "denied" | "error" | "none"

export default function MachinesPage() {
  const router = useRouter()
  const [state, setState] = useState<PageState>("loading")
  const [cameras, setCameras] = useState<DetectedCam[]>([])
  const [errorMsg, setErrorMsg] = useState("")
  const [watchingDevice, setWatchingDevice] = useState<string | null>(null)
  const [typeByDevice, setTypeByDevice] = useState<Record<string, string>>({})

  // step 1: try to detect cams right away (hopefully this works lol)
  useEffect(() => {
    detectCameras()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function detectCameras() {
    setState("loading")
    setErrorMsg("")

    try {
      // first check if we already have permission (without being creepy)
      // by trying to enumerate without asking first
      const devices = await navigator.mediaDevices.enumerateDevices()
      const videoDevices = devices.filter((d) => d.kind === "videoinput")
      const hasLabels = videoDevices.some((d) => d.label)

      // if no labels, we need permission first 🙄
      if (!hasLabels) {
        setState("permission")
        return
      }

      // we got labels, show the cams n stuff
      showCameras(videoDevices)
    } catch {
      setState("error")
      setErrorMsg("Could not access camera info (its giving error fr fr)")
    }
  }

  function showCameras(devices: MediaDeviceInfo[]) {
    const cams = devices
      .filter((d) => d.kind === "videoinput")
      .map((d) => ({
        deviceId: d.deviceId,
        label: d.label || `Camera ${d.deviceId.slice(0, 8)}...`,
      }))

    if (cams.length === 0) {
      setState("none")
      return
    }

    setCameras(cams)
    setState("list")
  }

  async function requestPermission() {
    setErrorMsg("")
    try {
      // ask for cam access (pls dont be creepy)
      const stream = await navigator.mediaDevices.getUserMedia({ video: true })
      // stop it right away, we just needed permission (we aint recording u lol)
      for (const track of stream.getTracks()) track.stop()

      // now enumerate with real labels (we got the goods)
      const devices = await navigator.mediaDevices.enumerateDevices()
      showCameras(devices)
    } catch (err: unknown) {
      const e = err as { name?: string; message?: string }
      if (e.name === "NotAllowedError" || e.name === "PermissionDeniedError") {
        setState("denied")
        setErrorMsg("Camera access denied. Allow it in ur browser settings n try again. (pls)")
      } else {
        setState("error")
        setErrorMsg(e.message ?? "Failed to access camera (big oof)")
      }
    }
  }

  async function handleWatch(cam: DetectedCam) {
    setWatchingDevice(cam.deviceId)
    const machineType = typeByDevice[cam.deviceId] ?? "camera"
    try {
      // see if we already have a machine for this camera (no cap)
      const machines = await api.getMachines()
      let machine = machines.find((m) => m.device_id === cam.deviceId)

      if (!machine) {
        // create one (yeet)
        const name = cam.label.replace(/\s*\(.*\)$/, "").trim() || "Camera"
        machine = await api.createMachine({
          name,
          device_id: cam.deviceId,
          machine_type: machineType,
        })
      } else if (machine.machine_type !== machineType) {
        machine = await api.updateMachineType(machine.id, machineType)
      }

      router.push(`/machines/${machine.id}`)
    } catch {
      setErrorMsg("Failed to start, is the backend even running? 💀")
    } finally {
      setWatchingDevice(null)
    }
  }

  // ──────── render (this is where the magic happens) ────────

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="show"
      className="space-y-6"
    >
      {/* header (very important) */}
      <motion.div variants={itemVariants} className="flex items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--color-foreground)]">
          Monitors
        </h1>
        {state === "list" && (
          <Badge variant="outline" className="px-3 py-1 text-xs font-medium">
            {cameras.length} camera{cameras.length !== 1 ? "s" : ""}
          </Badge>
        )}
        {state === "list" && (
          <button
            type="button"
            onClick={detectCameras}
            className="ml-auto inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
          >
            <RefreshCw className="size-3" />
            Re-scan
          </button>
        )}
      </motion.div>

      {/* loading state */}
      {state === "loading" && (
        <motion.div
          variants={itemVariants}
          className="glass-card flex flex-col items-center justify-center rounded-2xl py-24"
        >
          <div className="size-10 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <p className="mt-4 text-sm text-muted-foreground">Detecting cameras... fr fr</p>
        </motion.div>
      )}

      {/* permission request */}
      {state === "permission" && (
        <motion.div variants={itemVariants}>
          <StatePanel
            icon={Camera}
            tone="primary"
            size="lg"
            className="p-0 py-24"
            title="Camera Access Needed 👀"
            action={
              <Button
                variant="primary"
                size="sm"
                className="mt-6 gap-2"
                onClick={requestPermission}
              >
                <Camera className="size-4" />
                GIMME CAMERA ACCESS
              </Button>
            }
          >
            <p className="mt-2 max-w-sm text-center text-sm text-muted-foreground">
              Yo we need camera access to watch ur printer lol.
              Your vid stays on your device, the AI just looks at it for problems. no cap.
            </p>
          </StatePanel>
        </motion.div>
      )}

      {/* denied */}
      {state === "denied" && (
        <motion.div variants={itemVariants}>
          <StatePanel
            icon={AlertCircle}
            tone="danger"
            size="lg"
            className="p-0 py-24"
            title="Camera Blocked 😤"
            action={
              <Button
                variant="primary"
                size="sm"
                className="mt-6 gap-2"
                onClick={requestPermission}
              >
                <RefreshCw className="size-4" />
                Try Again pls
              </Button>
            }
          >
            <p className="mt-2 max-w-sm text-center text-sm text-muted-foreground">
              {errorMsg}
            </p>
            <p className="mt-1 text-xs text-muted-foreground/60">
              Check the address bar for the camera icon and allow it. or else.
            </p>
          </StatePanel>
        </motion.div>
      )}

      {/* error */}
      {state === "error" && (
        <motion.div variants={itemVariants}>
          <StatePanel
            icon={AlertCircle}
            tone="danger"
            size="lg"
            className="p-0 py-24"
            title="Something Went Wrong 💀"
            action={
              <Button
                variant="primary"
                size="sm"
                className="mt-6 gap-2"
                onClick={detectCameras}
              >
                <RefreshCw className="size-4" />
                Retry ig
              </Button>
            }
          >
            <p className="mt-2 text-sm text-muted-foreground">{errorMsg}</p>
          </StatePanel>
        </motion.div>
      )}

      {/* no cameras found */}
      {state === "none" && (
        <motion.div variants={itemVariants}>
          <StatePanel
            icon={Monitor}
            size="lg"
            className="p-0 py-24"
            title="No Cameras Found 💀"
            action={
              <Button
                variant="primary"
                size="sm"
                className="mt-6 gap-2"
                onClick={detectCameras}
              >
                <RefreshCw className="size-4" />
                Re-scan
              </Button>
            }
          >
            <p className="mt-2 text-sm text-muted-foreground">
              Plug in a camera or smth then re-scan
            </p>
          </StatePanel>
        </motion.div>
      )}

      {/* camera list */}
      {state === "list" && (
        <motion.div
          variants={containerVariants}
          className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3"
        >
          {cameras.map((cam) => (
            <motion.div key={cam.deviceId} variants={itemVariants}>
              <div className="glass-card rounded-2xl p-5 transition-all duration-200 hover:border-[var(--color-primary)]/30">
                <div className="flex items-center gap-3">
                  <div className="flex size-10 items-center justify-center rounded-xl bg-primary/10">
                    <Camera className="size-5 text-primary" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-foreground">
                      {cam.label}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {machineTypeLabel(typeByDevice[cam.deviceId] ?? "camera")}
                    </p>
                  </div>
                </div>

                <label className="mt-4 block text-xs text-muted-foreground">
                  Machine type
                  <select
                    value={typeByDevice[cam.deviceId] ?? "camera"}
                    onChange={(event) =>
                      setTypeByDevice((current) => ({
                        ...current,
                        [cam.deviceId]: event.target.value,
                      }))
                    }
                    className="mt-1 w-full rounded-lg border border-[var(--color-card-border)] bg-[var(--color-card)] px-2 py-1.5 text-sm text-[var(--color-foreground)] focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {MACHINE_TYPES.map((type) => (
                      <option key={type.value} value={type.value}>
                        {type.label}
                      </option>
                    ))}
                  </select>
                </label>

                <div className="mt-4 flex items-center gap-2">
                  <span className="status-dot idle" />
                  <span className="text-xs text-muted-foreground">Available</span>
                </div>

                <div className="mt-4">
                  <Button
                    variant="primary"
                    size="sm"
                    className="w-full gap-2"
                    onClick={() => handleWatch(cam)}
                    disabled={watchingDevice === cam.deviceId}
                  >
                    {watchingDevice === cam.deviceId ? (
                      <>
                        <div className="size-3.5 animate-spin rounded-full border-2 border-white border-t-transparent" />
                        Connecting...
                      </>
                    ) : (
                      <>
                        <Eye className="size-3.5" />
                        Watch Feed
                      </>
                    )}
                  </Button>
                </div>
              </div>
            </motion.div>
          ))}
        </motion.div>
      )}
    </motion.div>
  )
}
