.PHONY: setup setup-check runner-test run-smoke run-harbor run-task-fixer run-task-review run-trajectory-review verify-skill-runs run-final-audit test

setup:
	./scripts/setup.sh $(ARGS)

setup-check:
	./scripts/check-setup.sh $(ARGS)

test: runner-test
	python3 scripts/test_validate_scaffold.py
	python3 scripts/test_review_rules.py
	python3 scripts/test_package_submission.py
	./scripts/test_skill_workflow.sh

runner-test:
	PYTHONDONTWRITEBYTECODE=1 python3 scripts/test_harbor_runner.py

run-smoke:
	./harbor_runner.py task --no-remote --smoke-test $(ARGS)

run-harbor:
	./harbor_runner.py task $(ARGS)

run-task-fixer:
	./scripts/run-task-fixer.sh $(TARGET)

run-task-review:
	./scripts/run-task-review.sh $(TARGET)

run-trajectory-review:
	./scripts/run-trajectory-review.sh $(or $(TARGET),trajectories)

run-final-audit:
	./scripts/run-final-audit.sh $(TARGET)

verify-skill-runs:
	./scripts/verify-skill-runs.sh $(ARGS)
