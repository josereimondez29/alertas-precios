PY ?= /home/raspberrypi/portfolio/.venv/bin/python
PUERTO ?= 8765

.PHONY: install demo test servicio limpiar

install:
	$(PY) -m pip install -r requirements.txt

demo:
	PY=$(PY) PUERTO=$(PUERTO) bash scripts/demo.sh

test:
	$(PY) -m pytest -q

servicio:
	sudo cp deploy/alertas-precios.service /etc/systemd/system/
	sudo systemctl daemon-reload
	sudo systemctl enable --now alertas-precios

limpiar:
	rm -rf datos .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
