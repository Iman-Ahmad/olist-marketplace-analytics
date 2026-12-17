.PHONY: install pipeline test app

install:
	pip install -r requirements.txt pytest

pipeline:      ## rebuild the marts from the raw Kaggle CSVs in data/raw/
	PYTHONPATH=src python -m olist.pipeline

test:
	PYTHONPATH=src python -m pytest -q

app:
	PYTHONPATH=src streamlit run app/streamlit_app.py
