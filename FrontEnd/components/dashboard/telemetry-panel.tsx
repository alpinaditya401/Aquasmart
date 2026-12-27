"use client"

import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useEffect, useState } from "react"
import { heading, panel } from "@/components/ui/styles"
import { apiRequest, devicePath } from "@/lib/api/client"
import { type TelemetryRecord, TelemetryResponse } from "@/lib/api/schemas"
import { formatDateTime, formatNumber } from "@/lib/format"
import {
  assessTelemetry,
  lastRecordedSignals,
  measurementAge,
  retainTelemetry,
} from "@/lib/telemetry-validity"

// Raw telemetry is displayed without claiming calibrated water-quality limits.
export function TelemetryPanel({
  deviceId,
  records,
}: {
  deviceId: string
  records: TelemetryRecord[]
}) {
  const queryClient = useQueryClient()
  const queryKey = ["telemetry-live", deviceId]
  const { data, isError } = useQuery({
    queryKey,
    queryFn: async ({ signal }) => {
      const response = await apiRequest(
        devicePath(deviceId, "/telemetry?limit=100"),
        TelemetryResponse,
        { signal },
      )
      const previous = queryClient.getQueryData<{ telemetry: TelemetryRecord[] }>(queryKey)
      return { ...response, telemetry: retainTelemetry(response.telemetry, previous?.telemetry) }
    },
    initialData: { telemetry: records, notice: "" },
    staleTime: 0,
    refetchInterval: 1000,
    refetchOnWindowFocus: true,
  })
  const [now, setNow] = useState(0)
  useEffect(() => {
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const rows = retainTelemetry(data.telemetry)
  const record = rows[0] ?? null
  const signals = lastRecordedSignals(rows)
  const assessment = record && now > 0 ? assessTelemetry(record, now) : null
  const stale = assessment?.water === "stale"

  return (
    <section aria-labelledby="telemetri" className="space-y-4">
      <h2 id="telemetri" className={heading({ level: "panel", tone: "ink" })}>
        Pembacaan terakhir ESP32
      </h2>
      <p className="text-sm text-muted">
        Dicek setiap 1 detik. Angka terakhir tetap ditampilkan meskipun data belum diperbarui.
      </p>
      {isError ? (
        <p role="status" className={`${panel()} text-sm text-alarm-coral-text`}>
          Pembaruan sensor gagal. Pembacaan terakhir tetap ditampilkan; koneksi akan dicoba kembali.
        </p>
      ) : null}
      {!record ? (
        <p className={`${panel()} text-sm text-muted`}>
          Belum ada telemetri dari perangkat ini. Angka muncul setelah ESP32 tersambung ke WiFi dan
          mengirim data.
        </p>
      ) : (
        <>
          <p role="status" className={`${panel()} text-sm text-sediment-text`}>
            {record.simulation || record.provenance === "simulation" ? "SIMULASI · " : ""}
            {stale ? "Data lama · " : ""}Pengukuran terakhir: {formatDateTime(record.created_at)}
            {now > 0 ? ` · ${measurementAge(record.created_at, now)}` : ""}.
            {stale ? " Angka adalah pembacaan tersimpan." : ""}
          </p>
          <div className="grid gap-4 sm:grid-cols-2">
            {signals.map(({ label, value, unit, record: source }, index) => (
              <RawReading
                key={["suhu", "kekeruhan", "tds", "level"][index]}
                id={`telemetri-${["suhu", "kekeruhan", "tds", "level"][index]}`}
                label={label}
                value={value}
                decimals={unit === "mV" || unit === "ppm" || (unit === "%" && index === 3) ? 0 : 1}
                unit={unit}
                emptyLabel="Belum pernah terbaca"
                note={
                  index === 0
                    ? "Suhu yang dibaca sensor DS18B20."
                    : index === 1
                      ? "Pemetaan sinyal mentah; belum NTU terkalibrasi."
                      : index === 2 && unit === "mV"
                        ? "Tegangan sensor TDS; belum ppm terkalibrasi."
                        : index === 3 && unit === "cm"
                          ? "Jarak pantulan sensor ultrasonik."
                          : "Nilai tersimpan dari perangkat."
                }
                detail={
                  source
                    ? `${source.simulation || source.provenance === "simulation" ? "SIMULASI · " : ""}Diukur ${formatDateTime(source.created_at)}${source.created_at !== record.created_at ? " · nilai sebelumnya" : ""}`
                    : null
                }
              />
            ))}
          </div>
          <p className="text-xs text-muted">
            Paket diterima server {formatDateTime(record.received_at)}. Waktu pada tiap kartu adalah
            waktu pengukuran sensor tersebut. Sinyal mentah memakai satuan aslinya; pH air belum
            tersedia dari konfigurasi sensor ini.
          </p>
          <details className={`${panel()} text-sm`}>
            <summary className="min-h-11 cursor-pointer font-semibold text-ink">
              Lihat data mentah untuk pemeriksaan
            </summary>
            <p className="my-3 text-muted">
              Angka berikut adalah sinyal sensor, bukan bukti ada air atau hasil pengukuran air yang
              valid.
            </p>
            <dl className="grid gap-3 sm:grid-cols-2">
              {[
                ["Suhu sensor (bisa suhu udara)", record.temperature, "°C"],
                ["Tegangan TDS", record.tds_mv, "mV"],
                ["Tegangan kekeruhan", record.turbidity_mv, "mV"],
                ["Pemetaan kekeruhan", record.turbidity_mapping_percent, "%"],
                ["Jarak pantulan HY-SRF05", record.water_distance_cm, "cm"],
                ["Referensi tinggi wadah", record.tank_height_cm, "cm"],
              ].map(([label, value, unit]) => (
                <div key={String(label)}>
                  <dt className="text-muted">{label}</dt>
                  <dd className="font-data text-ink">
                    {typeof value === "number"
                      ? `${formatNumber(value, 1)} ${unit}`
                      : "Tidak terbaca"}
                  </dd>
                </div>
              ))}
            </dl>
          </details>
        </>
      )}
    </section>
  )
}

function RawReading({
  id,
  label,
  value,
  decimals,
  unit,
  note,
  detail,
  emptyLabel = "Belum ada data",
}: {
  id: string
  label: string
  value: number | null
  decimals: number
  unit: string
  note: string
  detail: string | null
  emptyLabel?: string
}) {
  return (
    <article
      aria-labelledby={id}
      className="sensor-card rounded-panel border border-foam-line bg-surface-white p-5"
    >
      <h3 id={id} className="text-sm font-semibold text-ink">
        {label}
      </h3>
      {value === null ? (
        <p className="mt-3 text-lg text-muted">{emptyLabel}</p>
      ) : (
        <p className="mt-3 font-data text-4xl text-deep-current">
          {formatNumber(value, decimals)}
          <span className="ml-1.5 text-base text-muted">{unit}</span>
        </p>
      )}
      <p className="mt-2 text-sm font-semibold text-muted">{note}</p>
      {detail ? <p className="mt-1 text-xs text-muted">{detail}</p> : null}
    </article>
  )
}
