# ─────────────────────────────────────────────────────────────
# Stage 1: Build the React dashboard
# ─────────────────────────────────────────────────────────────
FROM node:22-alpine AS react-build

WORKDIR /build

# Install dashboard dependencies
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci

# Copy source and build
COPY dashboard/ ./
RUN npm run build
# Output: /build/dist


# ─────────────────────────────────────────────────────────────
# Stage 2: Final image — Python 3.12 + Node 22
# ─────────────────────────────────────────────────────────────
FROM python:3.12-slim

# Install Node.js 22 into the Python image
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates gnupg \
  && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
  && apt-get install -y --no-install-recommends nodejs \
  && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# ── Python dependencies ──────────────────────────────────────
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# ── Node dependencies ────────────────────────────────────────
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# ── Application code ─────────────────────────────────────────
COPY *.py ./
COPY server.js ./

# ── Copy built React app from Stage 1 ────────────────────────
COPY --from=react-build /build/dist ./dashboard/dist

# Railway injects PORT at runtime
ENV PORT=3000
EXPOSE 3000

CMD ["node", "server.js"]
