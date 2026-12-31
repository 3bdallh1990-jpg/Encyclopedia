#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
npx -y tailwindcss@3.4.17 -c tailwind.config.js -i src/styles.css -o assets/styles.min.css --minify
ls -lh assets/styles.min.css
