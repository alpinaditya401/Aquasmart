"""Compile and execute the actual firmware's start-deadline policy on a host."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SKETCH = Path(__file__).resolve().parents[1] / 'aquasmart_esp32'


class ManualCommandPolicyTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'g++ required for host actuator test')
    def test_actual_actuator_closes_at_manual_duration_and_millis_wrap(self):
        arduino = r'''
#pragma once
#include <stdint.h>
extern uint32_t fakeNow;
inline uint32_t millis() { return fakeNow; }
struct Console { template<typename... T> void printf(const char*, T...) {} void println(const char*) {} };
inline Console Serial;
constexpr int OUTPUT=1, HIGH=1, LOW=0;
inline void pinMode(int,int) {} inline void digitalWrite(int,int) {}
'''
        common = r'''
#pragma once
#include "Arduino.h"
constexpr bool ENABLE_PUMP=false, ENABLE_FEEDER=true, RELAY_ACTIVE_LOW=true, PUMP_ON_AT_BOOT=false;
constexpr int PIN_RELAY_POMPA=26, PIN_SERVO_PAKAN=13, SERVO_CLOSED_DEG=0, SERVO_OPEN_DEG=60;
constexpr uint32_t FEED_OPEN_MS=1500, FEED_INTERVAL_MS=1000000;
constexpr bool FEED_USE_INTERVAL=true;
constexpr int FEED_HOUR_1=7, FEED_HOUR_2=17;
inline bool due(uint32_t now, uint32_t deadline) { return int32_t(now-deadline)>=0; }
'''
        servo = r'''
#pragma once
struct Servo {
  bool ready=false; int angle=-1;
  bool attached() { return ready; } void setPeriodHertz(int) {}
  void attach(int,int,int) { ready=true; } void write(int value) { angle=value; }
};
struct ESP32PWM { static void allocateTimer(int) {} };
'''
        preferences = r'''
#pragma once
#include <stdint.h>
struct Preferences {
  bool begin(const char*,bool) { return true; }
  int64_t getLong64(const char*,int64_t value) { return value; }
  void putLong64(const char*,int64_t) {} void end() {}
};
'''
        program = r'''
#include <cassert>
#include "Arduino.h"
uint32_t fakeNow=4000; bool otaBusy=false;
#include "aqs_actuators.h"
int main() {
  for (uint32_t start : {4000U, 4294967000U}) {
    for (uint32_t duration : {1000U, 8000U, 10000U}) {
      fakeNow=start; initActuators();
      assert(beriPakan(duration));
      assert(feederOpen && feeder.angle==SERVO_OPEN_DEG);
      assert(!beriPakan(1000));
      fakeNow=start+duration-1; updateFeeder(fakeNow);
      assert(feederOpen);
      fakeNow=start+duration; updateFeeder(fakeNow);
      assert(!feederOpen && feeder.angle==SERVO_CLOSED_DEG);
    }
  }
  otaBusy=true; assert(!beriPakan(1000)); otaBusy=false;
  assert(!beriPakan(0)); assert(!beriPakan(10001));
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name, text in {'Arduino.h': arduino, 'aqs_common.h': common,
                               'ESP32Servo.h': servo, 'Preferences.h': preferences,
                               'test.cpp': '#include <initializer_list>\n' + program}.items():
                (work / name).write_text(text)
            shutil.copy2(SKETCH / 'aqs_actuators.h', work / 'aqs_actuators.h')
            subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-I', str(work), str(work / 'test.cpp'), '-o', str(work / 'test')], check=True)
            subprocess.run([str(work / 'test')], check=True)

    @unittest.skipUnless(shutil.which('g++'), 'g++ required for host policy test')
    def test_manual_start_deadline_and_invalid_commands(self):
        program = r'''
#include <cassert>
#include "aqs_command_policy.h"
int main() {
  const int64_t created = 1798378228;
  assert(manualFeedDeadline(created, created + 300) == created + 10);
  assert(manualFeedDeadline(created, created + 3) == created + 3);
  assert(manualFeedMayStart(created, created + 300, created + 9, 10, true, false));
  assert(!manualFeedMayStart(created, created + 300, created + 10, 1, true, false));
  assert(!manualFeedMayStart(created, created + 3, created + 3, 1, true, false));
  assert(!manualFeedMayStart(created, created + 300, created - 3, 1, true, false));
  assert(!manualFeedMayStart(100, created + 300, created, 1, true, false));
  assert(!manualFeedMayStart(created, created + 300, created, 0, true, false));
  assert(!manualFeedMayStart(created, created + 300, created, 11, true, false));
  assert(!manualFeedMayStart(created, created + 300, created, 1, false, false));
  assert(!manualFeedMayStart(created, created + 300, created, 1, true, true));
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'test.cpp').write_text(program)
            subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-I', str(SKETCH), str(work / 'test.cpp'), '-o', str(work / 'test')], check=True)
            subprocess.run([str(work / 'test')], check=True)


if __name__ == '__main__':
    unittest.main()
