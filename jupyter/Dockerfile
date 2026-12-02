FROM python:3.12-slim

COPY requirements.txt /tmp/jupyter-requirements.txt
RUN pip install --no-cache-dir -r /tmp/jupyter-requirements.txt

RUN useradd --create-home --uid 1000 jupyter
USER jupyter
WORKDIR /home/jupyter/notebooks
CMD ["jupyter", "lab", "--ip=0.0.0.0", "--port=8888", "--no-browser"]
