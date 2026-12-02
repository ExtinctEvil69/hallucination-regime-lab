"""Generate a separate post-hoc H6 breakdown from existing outputs; no live inference.

python3 explore_h6_questions.py --out results/h6_questions_exploratory_v1
Existing output directories are refused. The locked H6 artifacts remain read-only.
"""
import argparse
from pathlib import Path

from regime_lab.evaluation import h6_prefix, h6_questions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/h6_questions_exploratory_v1"))
    args = parser.parse_args(argv)
    if args.out.exists():
        parser.error("Output already exists; select a new versioned directory")
    analysis = h6_questions.build_analysis(h6_prefix.ROOT)
    for path in (Path(__file__).resolve(), Path(h6_questions.__file__).resolve()):
        analysis["source_sha256"][str(path.relative_to(h6_prefix.ROOT))] = h6_prefix.sha256_file(path)
    h6_questions.publish(args.out, analysis, h6_questions.render_report(analysis),
                         h6_questions.render_questions(analysis))
    for domain, data in analysis["domains"].items():
        print(f"{domain}: {len(data['questions'])} tested questions; exhaustive metadata categories; exploratory only")
    print(f"Generated {args.out / 'report.md'} and {args.out / 'questions.md'}")


if __name__ == "__main__":
    main()
