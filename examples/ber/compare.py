"""Synthetic example: compare two declared channels without a simulator."""
import json
import os
from pathlib import Path

params = json.loads(os.environ["ARS_PARAMS"])
label = params["algorithm"]
value = {"baseline": "0.1000", "candidate": "0.0764"}[label]
Path(label + ".csv").write_text(f"snr_db,ber\n15,{value}\n", encoding="utf8")
