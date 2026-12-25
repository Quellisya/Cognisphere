FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
# B1 loads these two original project models only after an explicit 3D request.
COPY docs/v2r/evidence/A7/celestial/management-star.glb docs/v2r/evidence/A7/celestial/ml-planet.glb /docs/v2r/evidence/A7/celestial/
COPY release_notices.mjs ./release_notices.mjs
RUN npm run build && node release_notices.mjs .

FROM python:3.13-slim-bookworm
WORKDIR /opt/cognisphere
COPY LICENSE requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home cognisphere && mkdir /data && chown cognisphere /data
COPY *.py ./
COPY --from=web /web/dist ./frontend/dist
USER cognisphere
ENV PYTHONDONTWRITEBYTECODE=1
ENV COGNISPHERE_VOLUME=/data
CMD ["python","-m","uvicorn","server:app","--host","0.0.0.0","--port","8765","--no-proxy-headers"]
