FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir numpy scipy requests eccodes
COPY build-long-gfs.py build-long-hd.py ./
COPY server/worker.py server/worker.py
ENV ATLAS_RAW_DIR=/data/raw PYTHONUNBUFFERED=1
CMD ["python","server/worker.py"]
