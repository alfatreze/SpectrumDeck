.PHONY: verdict test-host visual-review test-formal test-formal-bmc test-formal-prove test-sim gate-map fit

verdict:
	python3 tools/verdict.py

test-host:
	python3 -m unittest discover -s tests/host -p "test_*.py" -v

test-formal-bmc:
	python3 tools/run_formal.py --mode bmc

test-formal-prove:
	python3 tools/run_formal.py --mode prove

test-formal:
	python3 tools/run_formal.py --mode all

visual-review:
	python3 -c "import sys; sys.path.insert(0, 'tools'); import renderer_reference; renderer_reference.golden_library()"

test-sim:
	@echo "not yet wired: Verilator/Icarus whole-core simulation under tests/sim/ (M0 next gate)"; exit 1

gate-map:
	@echo "Quartus hold active: structural map gate disabled until M0 sim gate passes and owner lifts hold"; exit 1

fit:
	@echo "Quartus hold active: full fit disabled until structural map gate passes and owner lifts hold"; exit 1
