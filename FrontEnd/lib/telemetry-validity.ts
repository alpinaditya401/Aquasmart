import type { TelemetryRecord } from "./api/schemas"

export type WaterState = "unknown" | "invalid" | "empty" | "present" | "stale"

export function assessTelemetry(record: TelemetryRecord, now: number) {
  const received = Date.parse(record.received_at)
  const age = now - received
  const lag = received - Date.parse(record.created_at)
  let water: WaterState = "unknown"
  let message = "Keberadaan air belum terverifikasi. Referensi tinggi wadah belum dikonfirmasi."
  const distance = record.water_distance_cm
  const height = record.tank_height_cm
  if (
    !Number.isFinite(age + lag) ||
    age > 10_000 ||
    age < -5_000 ||
    lag < -5_000 ||
    lag > 10_000 ||
    age + lag > 10_000 ||
    age + lag < -5_000
  ) {
    water = "stale"
    message =
      "Data sensor sudah lama atau waktu tidak sesuai. Kondisi air saat ini belum diketahui."
  } else if (distance === null || height === null) {
    message = "Keberadaan air belum terverifikasi. Sensor level belum menghasilkan jarak."
  } else if (
    distance < 2 ||
    distance > 450 ||
    height < 2 ||
    height > 450 ||
    distance > height + 1
  ) {
    water = "invalid"
    message = "Pembacaan level belum valid. Periksa arah sensor, pantulan, dan tinggi wadah."
  } else if (record.water_level_reference_confirmed) {
    // HY-SRF05: 2–450 cm. Bottom tolerance is 1 cm; shallow water is labelled explicitly.
    water = distance >= height - 1 ? "empty" : "present"
    message =
      water === "empty"
        ? "Tidak ada air terukur atau air sangat dangkal (kedalaman paling banyak 1 cm)."
        : "Air terindikasi dari jarak ultrasonik dengan referensi wadah yang dikonfirmasi."
  }
  const immersed = water === "present" && record.water_probes_immersed === true
  const blocked =
    water === "stale"
      ? "Data sudah lama"
      : water === "empty"
        ? "Tidak ada air terukur"
        : "Belum valid"
  const reason =
    water === "present" && !immersed ? "Posisi probe terendam belum dikonfirmasi." : message
  const tdsInRange =
    record.tds_mv !== null &&
    record.tds_mv >= 0 &&
    record.tds_mv <= 2300 &&
    record.tds_ppm_estimate !== null &&
    record.tds_ppm_estimate >= 0 &&
    record.tds_ppm_estimate <= 1000
  const tdsStatus = !immersed
    ? blocked
    : !tdsInRange
      ? "Sinyal belum valid"
      : !record.calibrated
        ? "Belum terkalibrasi"
        : "Terbaca"
  return {
    water,
    message,
    immersed,
    blocked,
    reason,
    temperature: immersed && record.temperature_status === "ok" ? record.temperature : null,
    tds: immersed && tdsInRange && record.calibrated ? record.tds_ppm_estimate : null,
    tdsStatus,
    turbidity: immersed ? record.turbidity_mapping_percent : null,
    level: water === "present" || water === "empty" ? record.water_level_percent : null,
    tdsNote: !immersed
      ? reason
      : !tdsInRange
        ? "Sinyal tidak tersedia atau di luar rentang SEN0244 (0–2300 mV, 0–1000 ppm)."
        : !record.calibrated
          ? "Angka ppm disembunyikan sampai sensor dikalibrasi dengan larutan referensi."
          : "TDS dari sensor terkalibrasi",
  }
}

// Keep raw measurements independent. Only derived water metrics require
// a confirmed reference, immersion or calibration.
function range(value: number | null | undefined, min: number, max: number) {
  return value != null && value >= min && value <= max ? value : null
}

export function rawSignals(record: TelemetryRecord | undefined) {
  const distance = range(record?.water_distance_cm, 2, 450)
  const height = range(record?.tank_height_cm, 2, 450)
  return {
    temperature: record?.temperature_status === "ok" ? range(record.temperature, -55, 125) : null,
    turbidity: range(record?.turbidity_mapping_percent, 0, 100),
    tdsMv: range(record?.tds_mv, 0, 3300),
    distance: distance !== null && height !== null && distance > height + 1 ? null : distance,
  }
}

export function measurementAge(iso: string, now: number) {
  const seconds = Math.floor((now - Date.parse(iso)) / 1000)
  if (!Number.isFinite(seconds) || seconds < -5) return "Waktu pengukuran tidak sesuai"
  const elapsed = Math.max(0, seconds)
  return [
    elapsed >= 86400 && `${Math.floor(elapsed / 86400)} hari`,
    elapsed >= 3600 && `${Math.floor(elapsed / 3600) % 24} jam`,
    elapsed >= 60 && `${Math.floor(elapsed / 60) % 60} menit`,
    `${elapsed % 60} detik lalu`,
  ]
    .filter(Boolean)
    .join(" ")
}

// Validate the recorded values at receipt. Freshness is a separate display state.
export function recordedSignals(record: TelemetryRecord | undefined) {
  const state = record && assessTelemetry(record, Date.parse(record.received_at))
  const raw = rawSignals(record)
  const level = range(state?.level, 0, 100)
  const ppm = state?.tds
  return [
    { label: "Suhu sensor", value: raw.temperature, unit: "°C" },
    { label: "Kekeruhan mentah", value: raw.turbidity, unit: "%" },
    ppm != null
      ? { label: "TDS", value: ppm, unit: "ppm" }
      : { label: "Tegangan TDS", value: raw.tdsMv, unit: "mV" },
    level != null
      ? { label: "Level air", value: level, unit: "%" }
      : { label: "Jarak sensor", value: raw.distance, unit: "cm" },
  ]
}

// Keep cached measurements on a failed/empty refresh, scoped to the selected device.
// Measurement time wins over upload time so delayed packets do not replace newer data.
export function retainTelemetry(incoming: TelemetryRecord[], previous: TelemetryRecord[] = []) {
  const unique = new Map<string, TelemetryRecord>()
  for (const record of [...previous, ...incoming]) {
    unique.set(`${record.created_at}/${record.source_session}`, record)
  }
  return [...unique.values()]
    .sort(
      (a, b) =>
        Date.parse(b.created_at) - Date.parse(a.created_at) ||
        Date.parse(b.received_at) - Date.parse(a.received_at),
    )
    .slice(0, 100)
}

// Each sensor keeps its own last numeric reading, including a genuine zero.
// Carry its source row so an older fallback never inherits a newer timestamp.
export function lastRecordedSignals(records: TelemetryRecord[]) {
  const rows = retainTelemetry(records)
  return recordedSignals(undefined).map((empty, index) => {
    for (const record of rows) {
      const signal = recordedSignals(record)[index]
      if (signal && signal.value !== null) return { ...signal, record }
    }
    return { ...empty, record: null }
  })
}
