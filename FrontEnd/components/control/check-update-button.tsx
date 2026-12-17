"use client"

import { useState } from "react"
import { button } from "@/components/ui/styles"
import { useControlActuator } from "@/hooks/use-control"

export function CheckUpdateButton({ deviceId }: { deviceId: string }) {
  const update = useControlActuator(deviceId)
  const [sent, setSent] = useState(false)
  return (
    <div className="space-y-2">
      <button
        type="button"
        className={button({ className: "w-full" })}
        disabled={update.isPending}
        onClick={() => {
          setSent(false)
          update.mutate(
            { actuator: "ota_check", value: true, request_id: crypto.randomUUID() },
            {
              onSuccess: () => setSent(true),
            },
          )
        }}
      >
        {update.isPending ? "Mengirim perintah..." : "Cek Update"}
      </button>
      {sent ? (
        <p role="status" className="text-sm text-ink">
          Permintaan cek firmware sudah dikirim. Lihat riwayat perintah untuk balasannya.
        </p>
      ) : null}
      {update.isError ? (
        <p role="alert" className="text-sm text-alarm-coral-text">
          {update.error.message}
        </p>
      ) : null}
    </div>
  )
}
