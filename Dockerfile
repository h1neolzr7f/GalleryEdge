# syntax=docker/dockerfile:1

FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml README.md LICENSE ./
COPY packages ./packages
COPY apps ./apps
COPY tools ./tools

RUN pip install --no-cache-dir -e ".[panel,zh]" \
 && useradd -m -u 10001 ge \
 && mkdir -p /var/lib/galleryedge \
 && chown -R ge:ge /var/lib/galleryedge /app

USER ge
VOLUME ["/var/lib/galleryedge"]
EXPOSE 8787

CMD ["ge-demo", "--db", "sqlite:///var/lib/galleryedge/demo.db", "--count", "200", "--host", "0.0.0.0", "--port", "8787"]
