FROM ubuntu:24.04 AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake libgrpc++-dev libprotobuf-dev protobuf-compiler-grpc libgtest-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY CMakeLists.txt ./
COPY cpp/ cpp/
COPY proto/ proto/
COPY tests/cpp/ tests/cpp/
RUN cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    && cmake --build build --parallel 2 \
    && ctest --test-dir build --output-on-failure

FROM ubuntu:24.04 AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-venv libgrpc++1.51t64 libprotobuf32t64 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home halt
WORKDIR /app
COPY requirements-dev.txt requirements-web.txt ./
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements-web.txt
ENV PATH="/opt/venv/bin:${PATH}" PYTHONPATH=/app/python HALT_SERVER=/app/build/halt_server
COPY --chown=halt:halt . .
COPY --from=build --chown=halt:halt /src/build/halt_server /app/build/halt_server
RUN python scripts/generate_proto.py && mkdir -p reports && chown -R halt:halt reports
USER halt
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/state', timeout=2)"
CMD ["python", "-m", "uvicorn", "halt.web.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
