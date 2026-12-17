import { panel } from "@/components/ui/styles"
// Backend API.md: /control queues real device commands (simulation=false), and the ESP32
// takes them only when an actuator is enabled in its config. The notice sits above the
// controls, not in a footnote, because "Berhasil" in the history would otherwise read as
// proof that a motor moved.
export function ControlNotice() {
  return (
    <aside
      aria-label="Status kontrol"
      className={panel({ tone: "notice", className: "text-sm text-ink" })}
    >
      <p className="font-semibold text-sediment-text">Kontrol perangkat</p>
      <p className="mt-1">
        Perintah disimpan server lalu diambil ESP32. Status Berhasil berarti firmware telah
        memproses perintah. Amati alat untuk memastikan pompa atau servo bergerak.
      </p>
    </aside>
  )
}
