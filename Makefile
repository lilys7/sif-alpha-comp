PYTHON=$(shell which python)
PYTHON_VERSION_MIN=3.8
PYTHON_VERSION_CUR=$(shell $(PYTHON) -c 'import sys; print("%d.%d"% sys.version_info[0:2])')
PYTHON_VERSION_OK=$(shell $(PYTHON) -c 'import sys; cur_ver = sys.version_info[0:2]; min_ver = tuple(map(int, "$(PYTHON_VERSION_MIN)".split("."))); print(int(cur_ver >= min_ver))')
ifeq ($(PYTHON_VERSION_OK), 0)
    $(error "Need python version >= $(PYTHON_VERSION_MIN). Current version is $(PYTHON_VERSION_CUR)")
endif

install: pyproject.toml .pre-commit-config.yaml
	python -m pip install poetry
	poetry install --no-dev

install-develop: pyproject.toml .pre-commit-config.yaml
	python -m pip install poetry
	poetry install
	poetry run pre-commit install

.PHONY : install-develop
