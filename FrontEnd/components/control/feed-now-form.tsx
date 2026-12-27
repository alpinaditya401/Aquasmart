"use client"

import { useRouter } from "next/navigation"
import { useState } from "react"
import { fieldProps } from "@/components/ui/a11y"
import { Field } from "@/components/ui/field"
import { button, control } from "@/components/ui/styles"
import { useCommands, useControlActuator } from "@/hooks/use-control"
import { ControlInput } from "@/lib/api/schemas"

// Manual commands follow the ESP32/backend range of 1 to 10 seconds.
const DEFAULT_SECONDS = 8
const HINT = "Durasi buka 1–10 detik. Batas mulai 10 detik setelah perintah diterima server."

export function FeedNowForm({ deviceId }: { deviceId: string }) {
  const router = useRouter()
  const feed = useControlActuator(deviceId)
  const [error, setError] = useState<string>()
  const [sentId, setSentId] = useState<string>()
  const commands = useCommands(deviceId)
  const sent = commands.data?.find((command) => command.id === sentId)
  const waiting = sent?.status === "pending" || sent?.status === "delivered"

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const raw = new FormData(event.currentTarget).get("duration")
    const parsed = ControlInput.safeParse({
      actuator: "feeder",
      value: true,
      duration: raw === "" ? Number.NaN : Number(raw),
      request_id: crypto.randomUUID(),
    })
    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message)
      return
    }
    setError(undefined)
    setSentId(undefined)
    feed.mutate(parsed.data, {
      onSuccess: ({ command }) => {
        setSentId(command?.id)
        router.refresh()
      },
    })
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-3">
      <Field id="feed-duration" label="Durasi pakan (detik)" hint={HINT} error={error}>
        <input
          name="duration"
          type="number"
          inputMode="numeric"
          min={1}
          max={10}
          defaultValue={DEFAULT_SECONDS}
          className={control()}
          {...fieldProps("feed-duration", { hint: HINT, error: error })}
        />
      </Field>
      <button
        type="submit"
        disabled={feed.isPending || waiting}
        className={button({ className: "w-full" })}
      >
        {feed.isPending ? "Mengirim perintah..." : "Beri pakan sekarang"}
      </button>
      {feed.isError ? (
        <p role="alert" className="text-sm text-alarm-coral-text">
          {feed.error.message}
        </p>
      ) : null}
      {sent && !feed.isPending ? (
        <p role="status" className="text-sm text-ink">
          {sent.status === "pending"
            ? "Menunggu ESP32 mengambil perintah, maksimal 10 detik."
            : sent.status === "delivered"
              ? "Perintah diterima ESP32. Menunggu laporan selesai."
              : sent.status === "succeeded"
                ? "ESP32 melaporkan siklus pakan selesai."
                : sent.status === "timeout"
                  ? "Batas waktu habis. Tidak ada konfirmasi pelaksanaan."
                  : "ESP32 melaporkan perintah gagal."}
        </p>
      ) : null}
    </form>
  )
}
