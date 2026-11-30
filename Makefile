.PHONY: verdict test-host visual-review test-formal test-sim gate-map fit

verdict:
	python3 tools/verdict.py

test-host:
	python3 -m unittest discover -s tests/host -p "test_*.py" -v

visual-review:
	python3 -c "import sys; sys.path.insert(0, 'tools'); import renderer_reference; renderer_reference.golden_library()"

test-formal:
	@echo "not yet wired: SymbiYosys proofs under tests/formal/ (M0 next gate)"; exit 1

test-sim:
	@echo "not yet wired: Verilator/Icarus whole-core simulation under tests/sim/ (M0 gate)"; exit 1

gate-map:
	@echo "Quartus hold active: structural map gate disabled until M0 formal/sim gates pass and owner lifts hold"; exit 1

fit:
	@echo "Quartus hold active: full fit disabled until structural map gate passes and owner lifts hold"; exit 1
