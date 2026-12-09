"""Configurações para testes de integração/E2E e para o CI.

As tabelas do sistema são ``managed = False`` (vêm do SQL legado), então o Django
não as cria no banco de teste. Os testes de integração as criam em tempo de execução
(ver ``clinica/support_integracao.py``). Aqui usamos SQLite em memória para que os
testes rodem em qualquer máquina, sem depender do MariaDB/XAMPP.

Uso:  python manage.py test --settings=config.settings_ci
"""
from .settings import *  # noqa: F401,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

# Hasher rápido apenas nos testes (o de produção, PBKDF2, é propositalmente lento).
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
