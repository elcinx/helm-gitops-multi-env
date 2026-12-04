FROM python:3.12-slim
WORKDIR /app
COPY server.py .
ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION}
RUN useradd -r -u 10001 appuser
USER 10001
EXPOSE 8080
CMD ["python", "server.py"]
