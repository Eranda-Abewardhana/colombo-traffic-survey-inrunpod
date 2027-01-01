"""Runs all training steps in order. Finished work is kept in TRAIN_ROOT, so a restart continues where it stopped."""

from __future__ import annotations

import os
import subprocess
import sys
import time

from .common import RESULT, ROOT, STAGES, STATUS, config, log, write_json

STEPS = [("frames", ["training.extract_frames"]), ("detect", ["training.label_frames", "detect"]), ("classify", ["training.label_frames", "classify"]),
         ("train", ["training.train_model"]), ("evaluate", ["training.evaluate_model"])]


def main() -> int:
    for stage in STAGES:
        (STATUS / f"{stage}.json").unlink(missing_ok=True)
    for name in ("report.md", "evaluation.json"):
        (RESULT / name).unlink(missing_ok=True)
    run = {"sha": os.environ.get("DEPLOY_SHA", ""), "branch": os.environ.get("TRAIN_BRANCH", ""), "started": time.time(), "state": "running", "config": config()}
    write_json(ROOT / "run.json", run)
    for stage, module in STEPS:
        log(f"=== {STAGES[stage]} ===")
        code = subprocess.run([sys.executable, "-u", "-m", *module]).returncode
        if code:
            log(f"FAILED: {STAGES[stage]} (exit code {code})")
            write_json(ROOT / "run.json", {**run, "state": "failed", "failed_stage": stage, "finished": time.time()})
            return code
    write_json(ROOT / "run.json", {**run, "state": "done", "finished": time.time()})
    log("All steps are done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
