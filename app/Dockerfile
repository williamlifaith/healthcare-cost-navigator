FROM python:3.11-slim

# Set non-interactive python environment and avoid bytecode writing
ENV PYTHONUNBUFFERED=1 \
	PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install build deps if needed (kept minimal here)
COPY requirements.txt .
RUN apt-get update \
	&& apt-get install -y --no-install-recommends postgresql-client \
	&& rm -rf /var/lib/apt/lists/* \
	&& pip install --no-cache-dir -r requirements.txt

# Copy app sources
COPY . .
COPY . .

# Copy and make entrypoint
RUN chmod +x /app/entrypoint.sh

# Expose the port (documentation) and run entrypoint
EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]