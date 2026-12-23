.PHONY: test build export demo-collect
test:
	$(MAKE) -C ../../infrastructure test
build:
	python3 scripts/build_workflow.py
export:
	python3 scripts/export_workflow.py
demo-collect:
	python3 scripts/demo.py collect
