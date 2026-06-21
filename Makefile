# Convenience targets. PYTEST_DISABLE_PLUGIN_AUTOLOAD keeps unrelated globally
# installed pytest plugins (e.g. ROS) from interfering with collection.
export PYTEST_DISABLE_PLUGIN_AUTOLOAD = 1

.PHONY: install install-dev test run clean

install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements.txt -r requirements-dev.txt

test:
	python -m pytest

run:
	python -m intruder_alarm

clean:
	rm -rf snapshots __pycache__ */__pycache__ .pytest_cache
