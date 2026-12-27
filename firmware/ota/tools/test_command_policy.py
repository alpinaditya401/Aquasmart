"""Compile and execute the actual firmware's start-deadline policy on a host."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SKETCH = Path(__file__).resolve().parents[1] / 'aquasmart_esp32'


class ManualCommandPolicyTests(unittest.TestCase):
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
