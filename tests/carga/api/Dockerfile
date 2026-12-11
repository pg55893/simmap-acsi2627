FROM python:3.12-slim
WORKDIR /carga
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY analise.py locustfile.py medir.py ./
ENTRYPOINT ["python", "medir.py"]
