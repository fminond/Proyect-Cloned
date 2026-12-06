from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "digest.yml"


def test_workflow_passes_optional_settings_to_job():
    wf = yaml.safe_load(WF.read_text())
    steps = wf["jobs"]["digest"]["steps"]
    env = next(s for s in steps if s.get("name", "").startswith("Generar"))["env"]
    for key in ("DIGEST_MODEL", "GMAIL_LABEL", "ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN"):
        assert key in env
