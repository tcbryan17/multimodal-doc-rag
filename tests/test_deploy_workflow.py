"""Pins the shape of the deploy gate (control C37) without needing a YAML parser.

We can't run GitHub Actions here, so these text checks guard the three properties that
matter: it is manual-only, the release check runs before the deploy step, and the deploy
step is real (no `if: false`) and installs a checksum-verified flyctl.
"""

from pathlib import Path

TEXT = (Path(__file__).resolve().parent.parent / ".github/workflows/deploy.yml").read_text()


def test_deploy_workflow_is_manual_only() -> None:
    assert "workflow_dispatch:" in TEXT
    for trigger in ("\n  push:", "\n  pull_request:", "\n  schedule:"):
        assert trigger not in TEXT


def test_release_check_runs_before_the_deploy_step() -> None:
    check = TEXT.index("uv run python scripts/release_check.py")
    deploy = TEXT.index("name: Deploy to Fly.io")
    assert check < deploy
    assert "uv run pytest" in TEXT[:check]  # the full check suite comes first too


def test_deploy_step_is_real_and_never_forced_to_run() -> None:
    assert "if: false" not in TEXT
    assert "PLACEHOLDER" not in TEXT
    deploy = TEXT[TEXT.index("name: Install flyctl") :]
    assert "always()" not in deploy
    assert 'flyctl deploy --app "$FLY_APP_NAME" --remote-only' in deploy
    assert "environment: production" in TEXT


def test_flyctl_install_is_after_release_check_and_checksum_verified() -> None:
    check = TEXT.index("uv run python scripts/release_check.py")
    install = TEXT.index("name: Install flyctl")
    deploy = TEXT.index("name: Deploy to Fly.io")
    smoke = TEXT.index("name: Smoke test /health")
    assert check < install < deploy < smoke
    block = TEXT[install:deploy]
    assert "sha256sum --check" in block
    assert "FLYCTL_SHA256" in block
    assert "exit 1" in block  # fails closed while the pinned values are empty


def test_fly_token_is_passed_by_env_not_the_command_line() -> None:
    deploy = TEXT[TEXT.index("name: Deploy to Fly.io") : TEXT.index("name: Smoke test")]
    assert "FLY_API_TOKEN: ${{ secrets.FLY_API_TOKEN }}" in deploy
    assert "--access-token" not in deploy
    assert "vars.FLY_APP_NAME" in deploy


def test_every_action_is_pinned_to_a_commit_sha() -> None:
    # ADR 0023: tags can be moved; a 40-hex commit SHA cannot.
    import re

    workflows = (Path(__file__).resolve().parent.parent / ".github/workflows").glob("*.yml")
    for wf in workflows:
        for ref in re.findall(r"uses:\s*(\S+)", wf.read_text()):
            assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref), f"{wf.name}: {ref}"


def test_ci_token_is_read_only() -> None:
    ci = (Path(__file__).resolve().parent.parent / ".github/workflows/ci.yml").read_text()
    assert "permissions:\n  contents: read" in ci


def test_copy_script_is_safe_and_has_a_dry_run() -> None:
    script = (Path(__file__).resolve().parent.parent / "scripts/copy_db_to_neon.sh").read_text()
    assert "set -euo pipefail" in script
    assert "--dry-run" in script
    assert "--no-owner" in script and "--no-privileges" in script
    assert "readonly_role.sql" in script
    assert 'echo "$TARGET_DATABASE_URL"' not in script
