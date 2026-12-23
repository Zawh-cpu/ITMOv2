.PHONY: install test typecheck build backend up browser mutation
WEB = argon-logistics/web
install:
	cd $(WEB) && npm ci
test:
	cd $(WEB) && npm test
typecheck:
	cd $(WEB) && npm run typecheck
build:
	cd $(WEB) && npm run build
backend:
	cd argon-logistics && dotnet test
up:
	$(MAKE) -C ../../infrastructure up
browser:
	python3 scripts/browser_check.py
mutation:
	python3 scripts/mutation_check.py
