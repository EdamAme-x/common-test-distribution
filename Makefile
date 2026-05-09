.PHONY: all sources links pdfs report plot clean distclean help

PYTHON ?= python3

help:
	@echo "Targets:"
	@echo "  make sources   - Fetch DNC answer-key HTMLs and Wayback CDX indexes"
	@echo "  make links     - Build data/links.tsv from sources/"
	@echo "  make pdfs      - Download every PDF, parse it, and aggregate"
	@echo "  make report    - Write data/report.md (Markdown report)"
	@echo "  make plot      - Write docs/images/distribution_simple.png"
	@echo "  make all       - Run every step above"
	@echo "  make clean     - Remove derived data (keeps PDF cache)"
	@echo "  make distclean - Remove everything including the PDF cache"

all: sources links pdfs report plot

sources:
	$(PYTHON) scripts/fetch_sources.py

links: sources
	$(PYTHON) scripts/collect_links.py data/links.tsv

pdfs: links
	$(PYTHON) scripts/run_all.py

report:
	$(PYTHON) scripts/report.py

plot:
	$(PYTHON) scripts/plot.py

clean:
	rm -rf data/answers data/distribution.tsv data/distribution_by_year.tsv \
	       data/per_pdf_stats.tsv data/skipped.tsv data/report.md \
	       data/distribution_simple.png data/distribution_heatmap.png \
	       data/links.tsv

distclean: clean
	rm -rf pdfs sources
