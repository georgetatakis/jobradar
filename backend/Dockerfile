FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY jobradar/ jobradar/
RUN pip install --no-cache-dir . && useradd --system --no-create-home app
USER app
EXPOSE 8000
CMD ["uvicorn", "jobradar.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
