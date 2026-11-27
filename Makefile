.PHONY: all generate test demo run trace clean

all: generate test demo

generate:
	python -m gtm_pipeline generate

test:
	python -m unittest discover -s tests -t . -v

demo:
	python -m gtm_pipeline demo

run:
	python -m gtm_pipeline run

trace:
	python scripts/trace_lead.py "Meera Murphy"

clean:
	rm -rf output __pycache__ */__pycache__
