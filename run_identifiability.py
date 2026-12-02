"""Identifiability map for H2 (locked protocol results/exploratory_h2/PROTOCOL_identifiability.md).

  python3 run_identifiability.py run [--workers 10] [--hard-stop-h 12]   # resumable: existing shards are kept
  python3 run_identifiability.py summarize                              # new timestamped summary from shards
"""
import argparse
import time

from regime_lab.evaluation import identifiability as I

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("run", "summarize"))
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--hard-stop-h", type=float, default=None, help="at most the locked maximum (12 h)")
    a = ap.parse_args()
    log = lambda m: print(time.strftime("%H:%M:%S"), m, flush=True)
    if a.cmd == "run":
        I.run(workers=a.workers, hard_stop_h=a.hard_stop_h, log=log)
        I.summarize(log=log)
    else:
        I.summarize(log=log)
