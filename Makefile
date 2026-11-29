# Reproduce everything from a clean clone:  make all
PYTHON ?= python3
VENV   := .venv
PY     := $(VENV)/bin/python
RUN    := PYTHONPATH=src $(PY) -m census

.PHONY: all venv data samples results compare verify show clean spot-check-sheet spot-check-tally

all: venv data samples results compare verify

venv: $(VENV)/.ok
$(VENV)/.ok: requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install -q -r requirements.txt
	touch $@

data:            ## download the 12 pinned parquet shards (~1.1 GB) and check sha256
	scripts/download.sh data/raw

samples: venv    ## build the row index and draw both samples (asserts zero overlap)
	$(RUN) sample

results: venv    ## episodes, cutoff tables, missed CSV, waste, audit list
	$(RUN) run exploratory confirmatory

compare: venv    ## results/comparison.md against inputs/
	$(RUN) compare

verify:          ## fail if regenerated outputs differ from the committed ones
	@if git rev-parse --git-dir >/dev/null 2>&1; then \
	  git diff --stat --exit-code -- data/samples results && echo "outputs identical to committed versions"; \
	else echo "not a git checkout; skipping verify"; fi

show: venv       ## print messages of one trajectory: make show ROW=<row_id> FROM=i TO=j
	$(RUN) show "$(ROW)" --from $(or $(FROM),0) $(if $(TO),--to $(TO),)

spot-check-sheet: venv  ## human review sheet for the 20 audit episodes (needs `make data`)
	$(PY) -I scripts/spot_check.py sheet

spot-check-tally: venv  ## validate filled verdicts, write review/audit_human.md
	$(PY) -I scripts/spot_check.py tally

clean:
	rm -rf data/cache
