"""
debug_acoustid.py
------------------
TEMPORARY diagnostic script — not part of the final app.
This calls AcoustID one level lower than fingerprint.py does, so we can see
the *exact* error message the server sends back, instead of the generic
"status: error" that pyacoustid shows us by default.

Run it the same way as the fingerprint test:
    python debug_acoustid.py "X:\\path\\to\\song.mp3"
"""

import sys
import acoustid
from utils.config import ACOUSTID_API_KEY

filepath = sys.argv[1]

print(f"Using API key: '{ACOUSTID_API_KEY}'")
print(f"Key length: {len(ACOUSTID_API_KEY)}")
print("Fingerprinting file...")

duration, fingerprint = acoustid.fingerprint_file(filepath)
print(f"Duration: {duration} seconds")
if fingerprint:
    print(f"Fingerprint (first 60 chars): {fingerprint[:60]}...")
else:
    print("Failed to generate fingerprint")
    sys.exit(1)

print("Sending raw lookup request to AcoustID...")
raw_response = acoustid.lookup(ACOUSTID_API_KEY, fingerprint, duration, meta="recordings")

print("RAW RESPONSE FROM ACOUSTID:")
print(raw_response)