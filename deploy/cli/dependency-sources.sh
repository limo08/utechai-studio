#!/usr/bin/env bash

# Container images no longer have a regional mirror. Skill dependency sources
# remain opt-in through the explicit UTECH_DEPENDENCY_MIRROR and package-index
# environment variables; the launcher does not change them automatically.
utech_configure_dependency_sources() {
  return 0
}
