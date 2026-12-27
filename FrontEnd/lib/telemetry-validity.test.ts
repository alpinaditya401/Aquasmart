import assert from "node:assert/strict"
import { test } from "node:test"
import type { TelemetryRecord } from "./api/schemas.ts"
import {
  assessTelemetry,
  lastRecordedSignals,
  measurementAge,
  recordedSignals,
  retainTelemetry,
} from "./telemetry-validity.ts"

const now = Date.parse("2026-09-30T10:00:00Z")
const record: TelemetryRecord = {
  created_at: "2026-09-30T10:00:00Z",
  received_at: "2026-09-30T10:00:00Z",
  provenance: "device",
  simulation: false,
  source_session: "esp32-validity-test",
  temperature: 27,
  temperature_status: "ok",
  turbidity_adc: 1000,
  turbidity_mv: 1000,
  turbidity_sensor_mv: 1000,
  turbidity_mapping_percent: 70,
  soil_ph_adc: null,
  soil_ph_mv: null,
  tds_adc: 1000,
  tds_mv: 1200,
  tds_ppm_estimate: 445.5,
  water_distance_cm: 20,
  tank_height_cm: 50,
  water_level_percent: 60,
  ph_sensor: "soil_placeholder",
  calibrated: false,
}

test("existing firmware cannot claim water presence from numeric readings alone", () => {
  const result = assessTelemetry(record, now)
  assert.equal(result.water, "unknown")
  for (const key of ["temperature", "tds", "turbidity", "level"] as const)
    assert.equal(result[key], null)
})

test("0.9 cm echo never becomes a displayed 98 percent water level", () => {
  const result = assessTelemetry(
    {
      ...record,
      water_distance_cm: 0.9,
      water_level_percent: 98.2,
      water_level_reference_confirmed: true,
      water_probes_immersed: true,
    },
    now,
  )
  assert.equal(result.water, "invalid")
  assert.equal(result.level, null)
  assert.equal(result.tds, null)
})

test("empty or shallow pond suppresses water-probe values even if sensors still send numbers", () => {
  const result = assessTelemetry(
    {
      ...record,
      water_distance_cm: 50,
      water_level_percent: 0,
      water_level_reference_confirmed: true,
      water_probes_immersed: true,
    },
    now,
  )
  assert.equal(result.water, "empty")
  assert.equal(result.level, 0)
  assert.equal(result.temperature, null)
  assert.equal(result.tds, null)
  assert.equal(result.turbidity, null)
})

test("confirming water level alone cannot turn ambient temperature into water temperature", () => {
  const result = assessTelemetry({ ...record, water_level_reference_confirmed: true }, now)
  assert.equal(result.water, "present")
  assert.equal(result.level, 60)
  assert.equal(result.temperature, null)
  assert.equal(result.tds, null)
})

test("confirmed water and immersed probes still hide uncalibrated TDS", () => {
  const result = assessTelemetry(
    { ...record, water_level_reference_confirmed: true, water_probes_immersed: true },
    now,
  )
  assert.equal(result.temperature, 27)
  assert.equal(result.tds, null)
  assert.equal(result.tdsStatus, "Belum terkalibrasi")
  assert.equal(result.turbidity, 70)
})

test("out-of-range TDS is hidden while its raw diagnostic voltage is preserved", () => {
  const input = {
    ...record,
    tds_mv: 3134,
    tds_ppm_estimate: 2140.5,
    water_level_reference_confirmed: true,
    water_probes_immersed: true,
  }
  assert.equal(assessTelemetry(input, now).tds, null)
  assert.equal(assessTelemetry(input, now).tdsStatus, "Sinyal belum valid")
  assert.equal(input.tds_mv, 3134)
})

test("stale telemetry and missing or impossible echoes never claim current water presence", () => {
  assert.equal(assessTelemetry(record, now + 11_000).water, "stale")
  assert.equal(assessTelemetry(record, now - 6_000).water, "stale")
  assert.equal(assessTelemetry({ ...record, water_distance_cm: null }, now).water, "unknown")
  assert.equal(assessTelemetry({ ...record, water_distance_cm: 80 }, now).water, "invalid")
  assert.equal(assessTelemetry({ ...record, water_distance_cm: 451 }, now).level, null)
})

test("live uses actual units and never renews cached or delayed measurements", () => {
  const packet = { ...record, turbidity_mapping_percent: 0 }
  assert.deepEqual(
    recordedSignals(packet).map((s) => s.value),
    [27, 0, 1200, 20],
  )
  assert.equal(recordedSignals(packet)[2]?.unit, "mV")
  assert.ok(recordedSignals(undefined).every((s) => s.value === null))
  const delayed = { ...packet, created_at: "2026-09-30T09:58:00Z" }
  assert.equal(assessTelemetry(delayed, now).water, "stale")
  assert.deepEqual(recordedSignals(delayed), recordedSignals(packet))
  assert.equal(measurementAge(delayed.created_at, now), "2 menit 0 detik lalu")
  assert.equal(measurementAge(packet.created_at, now + 11000), "11 detik lalu")
  assert.equal(
    measurementAge(packet.created_at, now + 90061000),
    "1 hari 1 jam 1 menit 1 detik lalu",
  )
  assert.ok(
    recordedSignals({
      ...packet,
      temperature: 130,
      water_distance_cm: 0.9,
      tds_mv: 3500,
      turbidity_mapping_percent: -2,
    }).every((s) => s.value === null),
  )
})

test("a missing level echo never hides independent sensor readings", () => {
  const packet = {
    ...record,
    temperature: 29.8,
    turbidity_mapping_percent: 17.9,
    tds_mv: 3134,
    tds_ppm_estimate: 2140.5,
    water_distance_cm: null,
    tank_height_cm: null,
    water_level_percent: null,
    water_probes_immersed: false,
  }
  assert.deepEqual(
    recordedSignals(packet).map((s) => [s.value, s.unit]),
    [
      [29.8, "°C"],
      [17.9, "%"],
      [3134, "mV"],
      [null, "cm"],
    ],
  )
  assert.deepEqual(
    recordedSignals({ ...packet, temperature_status: "disconnected", water_distance_cm: 15 }).map(
      (s) => s.value,
    ),
    [null, 17.9, 3134, 15],
  )
})

test("each card retains its last measured number and original timestamp", () => {
  const latest = {
    ...record,
    created_at: "2026-09-30T10:00:01Z",
    received_at: "2026-09-30T10:00:01Z",
    temperature: null,
    temperature_status: "disconnected" as const,
    turbidity_mapping_percent: 0,
    tds_mv: 0,
    water_distance_cm: null,
  }
  const signals = lastRecordedSignals([record, latest])
  assert.deepEqual(
    signals.map(({ value }) => value),
    [27, 0, 0, 20],
  )
  assert.deepEqual(
    signals.map(({ unit }) => unit),
    ["°C", "%", "mV", "cm"],
  )
  assert.equal(signals[0]?.record?.created_at, record.created_at)
  assert.equal(signals[1]?.record?.created_at, latest.created_at)
  assert.equal(signals[3]?.record?.created_at, record.created_at)
  assert.equal(assessTelemetry(latest, now + 60_000).water, "stale")
  assert.equal(signals[0]?.value, 27)
})

test("empty refresh retains cached readings and delayed uploads do not replace newer measurements", () => {
  const delayed = {
    ...record,
    created_at: "2026-09-30T09:59:00Z",
    received_at: "2026-09-30T10:01:00Z",
    temperature: 20,
  }
  const rows = retainTelemetry([delayed, record], [record])
  assert.equal(rows.length, 2)
  assert.equal(lastRecordedSignals(rows)[0]?.value, 27)
  assert.deepEqual(retainTelemetry([], rows), rows)
  assert.ok(lastRecordedSignals([]).every(({ value, record }) => value === null && record === null))
})
