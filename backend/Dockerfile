FROM python:3.12-slim-bookworm AS junit
RUN python - <<'PY'
import time
from urllib.request import urlopen
from pathlib import Path
from zipfile import ZipFile

path = "org/junit/platform/junit-platform-console-standalone/1.11.4/junit-platform-console-standalone-1.11.4.jar"
for host in ("repo.maven.apache.org", "maven-central.storage-download.googleapis.com", "repo1.maven.org"):
    try:
        with urlopen(f"https://{host}/maven2/{path}", timeout=30) as stream:
            Path("/junit.jar").write_bytes(stream.read())
        with ZipFile("/junit.jar") as jar:
            jar.getinfo("org/junit/platform/console/ConsoleLauncher.class")
        break
    except OSError as error:
        print(host, error)
        time.sleep(2)
else:
    raise SystemExit("JUnit unavailable from Maven Central and mirrors")
PY

FROM eclipse-temurin:21-jdk AS java
WORKDIR /build
COPY --from=junit /junit.jar .
COPY quality/ShopTest.java .
RUN javac -cp junit.jar ShopTest.java && chmod 644 junit.jar

FROM python:3.12-slim-bookworm
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright JAVA_HOME=/opt/java/openjdk
ENV PATH="/opt/java/openjdk/bin:${PATH}"
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*
COPY --from=java /opt/java/openjdk /opt/java/openjdk
COPY --from=java /build/junit.jar /build/ShopTest.class quality/
COPY quality quality/
COPY app app/
COPY tests tests/
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
USER 10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
