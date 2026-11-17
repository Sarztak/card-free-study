#!/bin/bash
# Run the whole suite. Must pass before any study is (re)run and after every code change.
cd "$(dirname "$0")"
${PY:-python} -m pytest -q -p no:cacheprovider -W ignore "$@"
