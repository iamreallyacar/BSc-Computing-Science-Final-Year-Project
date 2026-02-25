#!/bin/bash
set -euo pipefail

SOURCE=main

pdflatex -interaction=nonstopmode "${SOURCE}.tex"
bibtex "${SOURCE}"
pdflatex -interaction=nonstopmode "${SOURCE}.tex"
pdflatex -interaction=nonstopmode "${SOURCE}.tex"