#!/usr/bin/env bash
# Build fixtures/JEP_Productions@RGB_NeoPuck_8ch.gdtf from fixtures/gdtf/ (GDTF = uncompressed zip, description.xml at the root).
set -euo pipefail
cd "$(dirname "$0")/../fixtures"
OUT="JEP_Productions@RGB_NeoPuck_8ch.gdtf"
rm -f "$OUT"
python3 -c "import xml.etree.ElementTree as E; E.parse('gdtf/description.xml')"   # fail on malformed XML
(cd gdtf && zip -q -0 -X "../$OUT" description.xml)
echo "built fixtures/$OUT"
