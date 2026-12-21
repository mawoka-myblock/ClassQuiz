# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

import os

# The tests read users through a route that is off unless this is set. It has to be set here, before
# pytest imports the classquiz package: the app decides at import time which routes it mounts.
os.environ.setdefault("ENABLE_TESTING_ROUTES", "true")
