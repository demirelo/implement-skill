"""Run the production campaign with the maintained local Luna bridge and Muse Reviewer.

This is the one supported native-host example.  Run setup first, then pass the same command again
after an interruption: ``run_campaign`` reads the canonical checkpoint and reconciles existing
branches/PRs before spending another Builder turn.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path

from implement_skill import NativeCodexBridge, run_campaign
from implement_skill.campaign_state import state_path
from implement_skill.native_codex import DEFAULT_MODEL, DEFAULT_REASONING_EFFORT
from implement_skill.profile import load_profile
from implement_skill.runtime_env import prepend_interpreter_path
from implement_skill.schema import validate_plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="checkout where the Plan should run")
    parser.add_argument(
        "--plan", type=Path, default=Path(__file__).with_name("plan.json"),
        help="canonical JSON Plan (default: examples/plan.json)",
    )
    parser.add_argument(
        "--codex", default="codex",
        help="native Codex executable (default: resolve codex from PATH)",
    )
    parser.add_argument(
        "--state-home", type=Path,
        help="home root for the durable canonical state (default: the current user's home)",
    )
    parser.add_argument(
        "--autonomy", choices=("ready", "auto-merge"), required=True,
        help="publication policy: leave a ready PR or request auto-merge",
    )
    parser.add_argument(
        "--builder", action="append", dest="builders",
        help="ordered configured Builder ID; repeat to provide reserves (default: luna)",
    )
    parser.add_argument(
        "--best-of-n", default="1", metavar="N|auto",
        help="explicit width or adaptive routing; re-use the same setting on resume (default: 1)",
    )
    args = parser.parse_args(argv)
    if args.best_of_n != "auto" and not (
        args.best_of_n.isascii() and args.best_of_n.isdigit() and int(args.best_of_n) >= 1
    ):
        parser.error("--best-of-n must be a positive integer or auto")
    width = "auto" if args.best_of_n == "auto" else int(args.best_of_n)
    builders = args.builders or ["luna"]


    repo = args.repo.resolve()
    plan = validate_plan(json.loads(args.plan.read_text(encoding="utf-8")))
    profile = load_profile(start=repo)
    if not profile:
        raise SystemExit(
            "No implement profile found. Run `python3 -m implement_skill.setup "
            "--builder luna --reviewer muse` first."
        )
    profile = dict(profile)
    profile["prefs"] = dict(profile.get("prefs", {}))
    profile["prefs"]["autonomy"] = args.autonomy
    state_home = args.state_home.resolve() if args.state_home is not None else None
    child_env = prepend_interpreter_path(os.environ.copy())
    pool = profile.get("pool", {})
    bridges = {
        builder: NativeCodexBridge(
            executable=args.codex, cwd=repo, env=child_env,
            reasoning_effort=pool[builder].get("effort", DEFAULT_REASONING_EFFORT),
        )
        for builder in builders
        if pool.get(builder, {}).get("backend") == "codex_mcp"
        and pool[builder].get("model") == DEFAULT_MODEL
    }
    result = run_campaign(
        repo,
        plan,
        models={"builders": builders, "reviewer": "muse", "best_of_n": width},
        profile=profile,
        builder_dispatchers=bridges,
        strict=True,
        env=child_env,
        state_home=state_home,
    )
    canonical_path = state_path(repo, home=state_home)
    print(json.dumps({
        "state_path": str(canonical_path),
        "items": {
            item_id: {
                "status": item.status,
                "merged": item.merged,
                "pr_url": item.pr_url,
                "error": item.error,
                "head_sha": item.head_sha or None,
                "criteria": {
                    key: value if isinstance(value, bool) else None
                    for key, evidence in item.criterion_evidence.items()
                    for value in (evidence.get("passed") if isinstance(evidence, dict)
                                  else evidence,)
                },
                "next": (
                    "none" if item.merged else
                    "review PR" if item.status == "ready" else
                    "re-run same command to reconcile draft and CI" if item.status == "draft" else
                    "re-run same command to reconcile forge state" if item.status == "queued" else
                    "inspect item error and canonical checkpoint"
                ),
            }
            for item_id, item in result.items.items()
        },
        "routing": {
            "requested_width": result.requested_builder_width,
            "planned_builders": list(result.selected_builders),
            "reason": result.width_reason,
        },
        "invocation_resources": asdict(result.resources) if result.resources is not None else None,
        "degraded_builders": list(result.degraded_builders),
    }, indent=2, sort_keys=True))
    return 0 if all(item.status in {"ready", "merged"} for item in result.items.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
