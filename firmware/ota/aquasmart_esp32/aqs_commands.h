#pragma once

// One command at a time. No HTTP while the feeder is open.
// ACK confirms the output cycle; physical movement needs observation/feedback.
#include <Arduino.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include "aqs_common.h"
#include "aqs_actuators.h"
#include "aqs_network.h"
#include "aqs_ota.h"
#include "aqs_command_policy.h"

uint32_t cmdNextPoll = 0, cmdNextAck = 0;
String cmdAckId, cmdAckStatus, cmdFeederId;
Preferences cmdJournal;
bool cmdStorageReady = false;

bool commandsSaveResult(const String &id, const String &status) {
  cmdAckId = id;
  cmdAckStatus = status;
  return cmdStorageReady && cmdJournal.putString("result", id + "|" + status) > 0;
}

void commandsInit() {
  cmdStorageReady = cmdJournal.begin("aqs_cmd", false);
  if (!cmdStorageReady) return;
  String saved = cmdJournal.getString("result", "");
  int divider = saved.indexOf('|');
  if (divider == 32) {
    cmdAckId = saved.substring(0, divider);
    cmdAckStatus = saved.substring(divider + 1);
  }
}

bool commandsAck(const String &id, const char *status) {
  JsonDocument body;
  body["status"] = status;
  String payload, response;
  serializeJson(body, payload);
  int http = netRequestControl("/api/device/devices/" + cfgDeviceId + "/commands/" + id + "/ack",
                               payload, response);
  Serial.printf("[CMD] ACK %s -> %s (HTTP %d)\n", id.c_str(), status, http);
  return http == 200 || http == 409;
}

bool commandsBusy() {
  return cmdFeederId.length() || cmdAckId.length();
}

void commandsHandleFeed(JsonObject command) {
  const String id = command["id"].as<String>();
  const bool typesOk = command["created_at"].is<int64_t>()
      && command["expires_at"].is<int64_t>() && command["duration"].is<int>()
      && command["value"].is<bool>() && command["simulation"].is<bool>();
  if (!typesOk || String(command["device_id"] | "") != cfgDeviceId) {
    commandsSaveResult(id, "failed");
    return;
  }
  const int64_t created = command["created_at"].as<int64_t>();
  const int64_t expires = command["expires_at"].as<int64_t>();
  const int duration = command["duration"].as<int>();
  if (!manualFeedMayStart(created, expires, time(nullptr), duration,
                         command["value"].as<bool>(), command["simulation"].as<bool>())) {
    commandsSaveResult(id, time(nullptr) >= manualFeedDeadline(created, expires) ? "timeout" : "failed");
    return;
  }
  // Persist failure before movement; reset recovery must never replay feeding.
  if (!commandsSaveResult(id, "failed")) return;
  if (time(nullptr) >= manualFeedDeadline(created, expires)) {
    commandsSaveResult(id, "timeout");
    return;
  }
  if (!beriPakan(uint32_t(duration) * 1000UL)) return;
  cmdFeederId = id;
  cmdAckId = "";
  cmdAckStatus = "";
  nextFeed = millis() + uint32_t(duration) * 1000UL + FEED_INTERVAL_MS;
  Serial.printf("[CMD] Pakan manual dimulai, umur perintah %lld detik, durasi %d detik.\n",
                static_cast<long long>(time(nullptr) - created), duration);
}

void commandsPoll() {
  String response;
  int http = netRequestControl("/api/device/devices/" + cfgDeviceId + "/commands?limit=1", "", response);
  if (http != 200) return;
  JsonDocument doc;
  if (deserializeJson(doc, response) || !doc["commands"].is<JsonArray>()) return;
  for (JsonObject command : doc["commands"].as<JsonArray>()) {
    String id = command["id"] | "";
    if (id.length() != 32) continue;
    String actuator = command["actuator"] | "";
    if (actuator == "feeder") {
      commandsHandleFeed(command);
    } else if (actuator == "ota_check") {
      OtaDecision decision;
      const int result = otaDecideUpdate(decision);
      if (!commandsSaveResult(id, result < 0 ? "failed" : "succeeded")) return;
      if (commandsAck(id, cmdAckStatus.c_str())) {
        cmdJournal.remove("result");
        cmdAckId = "";
        if (result == 1) otaApplyUpdate(decision);
      }
    } else {
      commandsSaveResult(id, "failed");
    }
    return;
  }
}

void commandsTick(uint32_t now) {
  if (!netConfigured || !netOnline() || otaBusy || feederOpen) return;
  if (cmdFeederId.length()) {
    commandsSaveResult(cmdFeederId, "succeeded");
    cmdFeederId = "";
  }
  if (cmdAckId.length()) {
    if (!due(now, cmdNextAck)) return;
    const bool accepted = commandsAck(cmdAckId, cmdAckStatus.c_str());
    cmdNextAck = millis() + 1000;
    if (accepted) {
      if (cmdStorageReady) cmdJournal.remove("result");
      cmdAckId = "";
      cmdAckStatus = "";
    }
    return;
  }
  if (!due(now, cmdNextPoll)) return;
  commandsPoll();
  cmdNextPoll = millis() + CMD_POLL_INTERVAL_MS;
}
