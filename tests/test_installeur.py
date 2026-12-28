import re
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "install.ps1"


def test_la_cle_api_est_saisie_masquee():
    prompts = [line for line in SCRIPT.read_text(encoding="utf-8-sig").splitlines()
               if re.search(r"Read-Host.*API_KEY", line)]
    assert prompts and all("-AsSecureString" in line for line in prompts)
