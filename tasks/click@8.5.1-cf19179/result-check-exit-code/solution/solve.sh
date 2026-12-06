#!/bin/bash
# Reference solution: apply the feature patch to the repository.
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/solution.patch
