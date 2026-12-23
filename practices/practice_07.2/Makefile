.PHONY: test provision demo collect report seed-previous
test:
	docker run --rm --entrypoint node -v $(CURDIR):/tests:ro n8nio/n8n:3.7.5 --test /tests/tests/support_core.test.js
provision:
	python3 scripts/provision.py
demo:
	python3 scripts/demo.py issues
collect:
	python3 scripts/demo.py collect
report:
	python3 scripts/demo.py report
seed-previous:
	python3 scripts/demo.py seed-previous
	python3 scripts/provision.py
