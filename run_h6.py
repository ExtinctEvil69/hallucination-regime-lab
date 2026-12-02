"""H6 induced-error prefix experiment (LOCKED protocol: results/h6_prefix/PROTOCOL.md).

  python3 run_h6.py design  --domain registry            # frozen design file (offline, pre-treatment records only)
  python3 run_h6.py run     --domain registry            # serial generation; resumable; needs Ollama
  python3 run_h6.py run     --domain registry --quiescence-verified "restarted ollama at HH:MM"
  python3 run_h6.py analyse                               # once, after both domains are complete

Both domains share one coordinator root (results/h6_prefix): one SERVER_LOCK for any H6 invocation, and an
unresolved attempt in either domain blocks dispatch in both until quiescence is recorded.
Every output is created exclusively and never overwritten.
"""
import argparse
import json
import sys

from regime_lab.evaluation import h6_prefix as h6

OUT = h6.ROOT / "results/h6_prefix"
DATASETS = {"registry": h6.ROOT / "runs/registry", "clinical": h6.ROOT / "runs/clinical"}


def design_path(domain):
    return OUT / f"design_{domain}.json"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("design", "run", "analyse"))
    ap.add_argument("--domain", choices=tuple(DATASETS))
    ap.add_argument("--quiescence-verified", default=None,
                    help="Record of how server quiescence was verified after an interrupted/uncertain attempt")
    a = ap.parse_args(argv)
    if a.command in ("design", "run") and not a.domain:
        ap.error("--domain is required")
    try:
        if a.command == "design":
            design = h6.build_design(DATASETS[a.domain], a.domain)
            h6.durable_exclusive_write(design_path(a.domain), design)
            print(f"{a.domain}: {design['n_eligible_dossiers']} dossiers, {design['n_eligible_turns']} eligible turns, "
                  f"swap rules {design['swap_rule_counts']}, planned jobs {len(h6.planned_jobs(design))}")
        elif a.command == "run":
            runner = h6.Runner(OUT, a.domain, design_path(a.domain), DATASETS[a.domain],
                               quiescence_note=a.quiescence_verified)
            print(json.dumps(runner.run()))
        else:
            loaded = {d: h6.load_run(OUT, d, design_path(d), DATASETS[d]) for d in h6.DOMAINS}
            res = h6.analyse({d: v[0] for d, v in loaded.items()}, {d: v[1] for d, v in loaded.items()})
            h6.durable_exclusive_write(OUT / "h6_results.json", res)
            print(json.dumps(res["primary"], indent=1))
    except (h6.StopInvocation, h6.EnvironmentMismatch, h6.DesignFailure, h6.InvalidRecord, FileExistsError) as exc:
        print(f"STOPPED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
