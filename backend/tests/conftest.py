"""Configuración mínima para tests sin tocar credenciales reales."""
import os

# El engine se construye al importar app.db.session, pero los tests unitarios
# no abren conexión. Los tests de integración usan TEST_DATABASE_URL.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://marketplace:marketplace@localhost:5432/marketplace_test",
)
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-no-usar-en-produccion")
