"""[NUEVO] Configuración para producción en Vercel + Supabase controlada por variables de entorno."""
import json
import os
import subprocess
import sys
from pathlib import Path
from django.test import SimpleTestCase

BASE_DIR = Path(__file__).resolve().parent.parent

LEER = (
    "import json; import ares_project.settings as s; d=s.DATABASES['default']; "
    "print(json.dumps({'ssl': d['OPTIONS']['sslmode'], "
    "'sin_cursores': d['DISABLE_SERVER_SIDE_CURSORS'], 'proxy': getattr(s, 'SECURE_PROXY_SSL_HEADER', None), "
    "'redir': s.SECURE_SSL_REDIRECT, 'cookie': s.SESSION_COOKIE_SECURE, 'csrf': s.CSRF_COOKIE_SECURE, "
    "'hsts': s.SECURE_HSTS_SECONDS, 'debug': s.DEBUG, 'hosts': s.ALLOWED_HOSTS, 'origenes': s.CSRF_TRUSTED_ORIGINS}))"
)


def cargar(**variables):
    """Carga settings en un proceso aparte para no alterar la configuración de las demás pruebas."""
    entorno = {**os.environ, 'DJANGO_SECRET_KEY': 'solo-para-pruebas-no-usar', **variables}
    salida = subprocess.run([sys.executable, '-c', LEER], cwd=BASE_DIR, env=entorno, capture_output=True, text=True)
    if salida.returncode != 0:
        raise AssertionError('No se pudo cargar settings:\n' + salida.stderr[-2000:])
    return json.loads(salida.stdout.strip().splitlines()[-1])


class ConfiguracionProduccionTests(SimpleTestCase):
    def test_variables_de_vercel_activan_tls_https_y_pooler(self):
        c = cargar(DJANGO_DEBUG='0', DJANGO_HTTPS='1', DJANGO_PROXY_HTTPS='1',
                   DJANGO_ALLOWED_HOSTS='ares.vercel.app', DJANGO_CSRF_TRUSTED_ORIGINS='https://ares.vercel.app',
                   DB_SSLMODE='require', DB_POOLER_TRANSACCION='1')
        self.assertEqual(c['ssl'], 'require')
        self.assertTrue(c['sin_cursores'])
        self.assertEqual(c['proxy'], ['HTTP_X_FORWARDED_PROTO', 'https'])
        self.assertTrue(c['redir'] and c['cookie'] and c['csrf'])
        self.assertGreaterEqual(c['hsts'], 31536000)
        self.assertFalse(c['debug'])
        self.assertEqual(c['hosts'], ['ares.vercel.app'])
        self.assertEqual(c['origenes'], ['https://ares.vercel.app'])

    def test_valores_locales_conservan_el_comportamiento_anterior(self):
        c = cargar(DJANGO_HTTPS='0', DJANGO_PROXY_HTTPS='0', DB_SSLMODE='prefer', DB_POOLER_TRANSACCION='0')
        self.assertEqual(c['ssl'], 'prefer')
        self.assertFalse(c['sin_cursores'])
        self.assertIsNone(c['proxy'])
        self.assertFalse(c['redir'] or c['cookie'] or c['csrf'])
