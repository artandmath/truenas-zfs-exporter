FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY exporter.py .

ENV EXPORTER_PORT=9109
EXPOSE 9109

USER nobody
CMD ["python", "-u", "exporter.py"]
