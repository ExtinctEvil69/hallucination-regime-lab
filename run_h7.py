"""H7 (LOCKED protocol: results/h7_prefix/PROTOCOL.md). Steps, in order:

  python3 run_h7.py collect    --domain registry     # R1: under the H7 server lock, env records pre/post
  python3 run_h7.py collect    --domain registry     # resume (identical command) if failures.json lists ids; <= 3 resumes
  python3 run_h7.py exclusions --domain registry     # R3: publish uncollected ids; closes that collection
  (same for clinical)
  python3 run_h7.py design     --part A --domain registry      # all four designs, after both collections
  python3 run_h7.py run        --part A --domain registry [--quiescence-verified "how"]
  python3 run_h7.py analyse                                     # once, after all four runs are complete

Every output is created exclusively and never overwritten.
"""
import argparse
import json
import sys

from regime_lab.evaluation import h7_prefix as h7


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("collect", "exclusions", "design", "run", "analyse"))
    ap.add_argument("--domain", choices=h7.DOMAINS)
    ap.add_argument("--part", choices=h7.PARTS)
    ap.add_argument("--quiescence-verified", default=None)
    a = ap.parse_args(argv)
    if a.command in ("collect", "exclusions", "design", "run") and not a.domain:
        ap.error("--domain is required")
    if a.command in ("design", "run") and not a.part:
        ap.error("--part is required")
    try:
        if a.command == "collect":
            print(json.dumps(h7.Collection(a.domain).run()))
        elif a.command == "exclusions":
            rec = h7.publish_exclusions(a.domain)
            print(f"{a.domain}: {rec['n_excluded']} uncollected ids excluded after {rec['collection_invocations']} invocation(s)")
        elif a.command == "design":
            for d in h7.DOMAINS:                                  # R5: designs only after both collections are closed
                h7.collection_status(d)
                if not (h7.OUT / f"collection_exclusions_{d}.json").is_file():
                    raise h7.StopInvocation(f"{d}: exclusions not published; both collections must be closed first")
            design = h7.build_design(a.part, a.domain)
            h7.durable_exclusive_write(h7.OUT / f"design_{a.part}_{a.domain}.json", design)
            print(f"{a.part}/{a.domain}: {design['n_eligible_dossiers']} prefixes, {design['n_eligible_turns']} eligible turns, "
                  f"bare-code exclusions {design['n_turns_excluded_bare_code']}, swap rules {design['swap_rule_counts']}, "
                  f"planned jobs {len(h7.planned_jobs(design))}")
        elif a.command == "run":
            print(json.dumps(h7.Runner(a.part, a.domain, quiescence_note=a.quiescence_verified).run()))
        else:
            loaded = {(p, d): h7.load_run(p, d) for p in h7.PARTS for d in h7.DOMAINS}
            res = h7.analyse({k: v[0] for k, v in loaded.items()}, {k: v[1] for k, v in loaded.items()})
            h7.durable_exclusive_write(h7.OUT / "h7_results.json", res)
            print(json.dumps(res["decisions"], indent=1))
    except (h7.StopInvocation, h7.EnvironmentMismatch, h7.DesignFailure, h7.InvalidRecord, FileExistsError) as exc:
        print(f"STOPPED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
