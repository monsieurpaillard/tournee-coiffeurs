web: python -m coiffeurs.seed.init_db && uvicorn coiffeurs.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips "*"
