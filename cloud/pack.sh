#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
zip -jq .venv/dispatch.zip cloud/dispatch.py
python -m pip install --target .venv/bundle --only-binary=:all: --python-version 3.9 --platform manylinux2014_x86_64 'boto3==1.38.46' 'openpyxl==3.1.5' 'defusedxml==0.7.1'
(cd .venv/bundle && zip -qr ../bundle.zip . -x '*/__pycache__/*' '*.pyc')
zip -jq .venv/bundle.zip cloud/consumer.py engine.py
