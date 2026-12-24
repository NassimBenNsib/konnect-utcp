"""A fake Konnect API on 127.0.0.1, and a real UTCP client that loads the manual."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from utcp.utcp_client import UtcpClient

ROOT = Path(__file__).resolve().parent.parent
MANUAL_PATH = ROOT / 'konnect.utcp.json'
API_KEY = 'test-api-key'
PAYMENT_ID = '6578a1b2c3d4e5f6a7b8c9d0'


class FakeKonnect:
    def __init__(self):
        self.requests = []
        self.responses = {}

    def answer(self, method, path, status, body):
        self.responses[(method, path)] = (status, body)


@pytest.fixture
def konnect():
    fake = FakeKonnect()

    class Handler(BaseHTTPRequestHandler):
        def _handle(self):
            length = int(self.headers.get('Content-Length') or 0)
            raw = self.rfile.read(length).decode() if length else None
            fake.requests.append({
                'method': self.command,
                'path': self.path,
                'headers': {k.lower(): v for k, v in self.headers.items()},
                'body': json.loads(raw) if raw else None,
            })
            status, body = fake.responses.get(
                (self.command, self.path.split('?')[0]),
                (404, {'errors': [{'code': 'NOT_FOUND', 'message': 'Paiement non trouvé'}]}),
            )
            if self.headers.get('x-api-key') != API_KEY:
                status, body = 401, {'errors': [{'code': 'AUTHENTICATE_TOKEN_INVALID', 'message': 'Error: Invalid Api Key'}]}
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _handle

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    fake.base_url = f'http://127.0.0.1:{server.server_address[1]}/api/v2'
    yield fake
    server.shutdown()
    server.server_close()


def client_config(variables):
    return {
        'variables': variables,
        'manual_call_templates': [{
            'name': 'konnect',
            'call_template_type': 'file',
            'file_path': str(MANUAL_PATH),
            'allowed_communication_protocols': ['http'],
        }],
    }


@pytest.fixture
async def client(konnect):
    utcp = await UtcpClient.create(config=client_config({
        'konnect_API_KEY': API_KEY,
        'konnect_BASE_URL': konnect.base_url,
    }))
    yield utcp
    await utcp.close()
