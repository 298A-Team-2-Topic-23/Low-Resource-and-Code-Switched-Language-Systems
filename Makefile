# 298-70 — source-to-warehouse demo entry points.
# Prefer these over remembering flag combinations. Gate failure (exit 3) means
# no manifest and no warehouse load; do not bypass it.

PYTHON ?= python3
SEED ?= 42
N_SYNTHETIC ?= 1200
DB ?= data/warehouse/lrcs.sqlite
STATS ?= reports/data_statistics.json
# [298-85] The synthetic demo writes here, never into reports/. Run from a fresh
# clone, the old targets replaced the committed real-HinGE statistics, figures 1-4
# and pipeline_monitor.json with synthetic values (reports/rehearsals/2026-11-11).
DEMO_OUT ?= out/demo
DEMO_STATS = $(DEMO_OUT)/reports/data_statistics.json

.PHONY: cloud-check cloud-deploy cloud-deploy-aws pipeline pipeline-offline pipeline-leak-demo pipeline-synthetic warehouse warehouse-demo monitor demo-298-70 test-warehouse help

help:
	@echo "Targets:"
	@echo "  pipeline            the whole pipeline, source to warehouse, on real HinGE (8 stages)"
	@echo "  pipeline-offline    the same chain on a synthetic corpus, no network"
	@echo "  pipeline-leak-demo  plant a leak and watch the gate stop the pipeline"
	@echo "  cloud-check         run the Google Cloud ETL job locally; writes what it would publish"
	@echo "  cloud-deploy        deploy it to Google Cloud (Cloud Shell): make cloud-deploy PROJECT=id"
	@echo "  cloud-deploy-aws    deploy it to AWS (CloudShell): make cloud-deploy-aws"
	@echo "  pipeline-synthetic  run the four-stage pipeline offline"
	@echo "  warehouse           load pipeline outputs into SQLite"
	@echo "  warehouse-demo      print the six demo SQL queries"
	@echo "  monitor             write reports/pipeline_monitor.json"
	@echo "  demo-298-70         pipeline -> load -> queries -> monitor"
	@echo "  test-warehouse      pytest for the warehouse package"

# scripts/pipeline.py: one command, every stage, one report (out/pipeline/<run id>/report.md).
pipeline:
	$(PYTHON) scripts/pipeline.py --seed $(SEED)

pipeline-offline:
	$(PYTHON) scripts/pipeline.py --synthetic --n-synthetic $(N_SYNTHETIC) --seed $(SEED)

pipeline-leak-demo:
	-$(PYTHON) scripts/pipeline.py --inject-leak 3 --seed $(SEED)

# cloud/etl_job.py and deploy/gcp/: the pipeline as a scheduled Google Cloud job.
cloud-check:
	$(PYTHON) cloud/etl_job.py --sink local:out/cloud_sink

cloud-deploy:
	bash deploy/gcp/deploy.sh $(PROJECT)

cloud-deploy-aws:
	bash deploy/aws/deploy.sh

pipeline-synthetic:
	$(PYTHON) scripts/run_pipeline.py --synthetic --n-synthetic $(N_SYNTHETIC) --seed $(SEED) \
		--raw-dir $(DEMO_OUT)/raw --processed-dir $(DEMO_OUT)/processed \
		--manifest-dir $(DEMO_OUT)/manifests --reports-dir $(DEMO_OUT)/reports --no-run-log

warehouse:
	$(PYTHON) scripts/load_warehouse.py --stats $(STATS) --db $(DB)

warehouse-demo:
	$(PYTHON) scripts/warehouse_demo.py --db $(DB)

monitor:
	$(PYTHON) scripts/monitor_pipeline.py --stats $(STATS) --out reports/pipeline_monitor.json

demo-298-70: pipeline-synthetic
	$(PYTHON) scripts/load_warehouse.py --stats $(DEMO_STATS) --processed-dir $(DEMO_OUT)/processed \
		--db $(DEMO_OUT)/lrcs.sqlite
	$(PYTHON) scripts/warehouse_demo.py --db $(DEMO_OUT)/lrcs.sqlite
	$(PYTHON) scripts/monitor_pipeline.py --stats $(DEMO_STATS) --out $(DEMO_OUT)/pipeline_monitor.json \
		--previous reports/pipeline_monitor.json
	@echo "demo-298-70 OK (outputs in $(DEMO_OUT)/; committed reports/ untouched)"

test-warehouse:
	$(PYTHON) -m pytest tests/test_warehouse.py -q

# The prototype needs mlx_lm, which lives in the virtualenv, not in the system
# interpreter the rest of these targets use. `make demo` ran $(PYTHON) and died with
# ModuleNotFoundError. DEMO_PYTHON prefers .venv and falls back to $(PYTHON), and the
# target says so rather than failing with an import error mid-demonstration.
DEMO_PYTHON := $(shell [ -x .venv/bin/python ] && echo .venv/bin/python || echo $(PYTHON))

demo:  ## ISA row 5: live prototype, audience picks the input (http://127.0.0.1:8000)
	@$(DEMO_PYTHON) -c "import mlx_lm" 2>/dev/null || { \
	  echo "mlx_lm is not importable by $(DEMO_PYTHON)."; \
	  echo "Install it:  python3 -m venv .venv && .venv/bin/pip install mlx-lm"; \
	  echo "Or point at an interpreter that has it:  make demo DEMO_PYTHON=/path/to/python"; \
	  exit 1; }
	$(DEMO_PYTHON) scripts/serve_demo.py --warm

demo-light:  ## same, M2 only -- about half the memory
	$(DEMO_PYTHON) scripts/serve_demo.py --warm --no-m1
