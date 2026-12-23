FROM eclipse-temurin:21-jdk AS java
WORKDIR /build
ADD https://repo.maven.apache.org/maven2/org/junit/platform/junit-platform-console-standalone/1.11.4/junit-platform-console-standalone-1.11.4.jar junit.jar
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
