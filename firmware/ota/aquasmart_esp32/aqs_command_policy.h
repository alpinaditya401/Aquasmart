#pragma once
#include <stdint.h>

// Start deadline is independent of the duration of the output cycle.
inline int64_t manualFeedDeadline(int64_t created, int64_t expires) {
  const int64_t startBy = created + 10;
  return expires < startBy ? expires : startBy;
}

inline bool manualFeedMayStart(int64_t created, int64_t expires, int64_t now,
                               int duration, bool value, bool simulation) {
  return !simulation && value && duration >= 1 && duration <= 10
      && created >= 1704067200LL && now >= created - 2
      && now < manualFeedDeadline(created, expires);
}
