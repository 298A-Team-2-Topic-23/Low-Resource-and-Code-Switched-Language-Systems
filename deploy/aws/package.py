#!/usr/bin/env python3
"""
Build the AWS Lambda deployment package: a zip of only what the pipeline needs.

    python3 deploy/aws/package.py build/lambda.zip

The pipeline is standard-library Python, and the Lambda runtime provides boto3, so
the package is the project's own code and the committed files the pipeline checks
against -- no libraries to install, nothing to compile.
"""

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# Directories of code, and single files the pipeline reads at run time.
DIRS = ("cloud", "scripts", "src", "common", "warehouse")
FILES = ("analysis/spelling_variants.tsv", "data/raw/MANIFEST.json",
         "data/processed/manifests/hinge_split_manifest.json", "reports/pipeline_monitor.json")
SKIP = ("__pycache__", ".pyc")


def files():
    for d in DIRS:
        for p in sorted((ROOT / d).rglob("*")):
            if p.is_file() and not any(s in str(p) for s in SKIP):
                yield p
    for f in FILES:
        yield ROOT / f


def build(out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files():
            z.write(p, p.relative_to(ROOT).as_posix())
            n += 1
    return n, out.stat().st_size


if __name__ == "__main__":
    n, size = build(sys.argv[1] if len(sys.argv) > 1 else "build/lambda.zip")
    print("lambda package: {} files, {:.1f} MB".format(n, size / 1e6))
