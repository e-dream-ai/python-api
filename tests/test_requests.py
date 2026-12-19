"""Timeouts and retries, against a local server that misbehaves on purpose."""

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import requests

from infinidream.client import api_client, file_client
from infinidream.client.api_client import ApiClient
from infinidream.client.dream_client import DreamClient
from infinidream.client.file_client import FileClient

OK, HANG, UNAVAILABLE, SLOW_READ = "ok", "hang", "unavailable", "slow read"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def handle_any(self):
        server = self.server
        behavior = server.behaviors.pop(0) if server.behaviors else OK
        length = int(self.headers.get("Content-Length", 0))
        body = b""
        while len(body) < length:
            if behavior == SLOW_READ:
                time.sleep(0.05)
            body += self.rfile.read(min(length - len(body), 1024 * 1024))
        server.received.append((self.command, self.path, body))
        if behavior == HANG:
            server.release.wait(5)
            self.close_connection = True
            return
        reply = json.dumps({"success": True, "data": {"dream": {"uuid": "u"}}}).encode()
        self.send_response(503 if behavior == UNAVAILABLE else 200)
        self.send_header("Content-Length", str(len(reply)))
        self.send_header("ETag", '"tag"')
        self.end_headers()
        self.wfile.write(reply)

    do_GET = do_POST = do_PUT = do_DELETE = handle_any

    def log_message(self, *args):
        pass


class RequestsTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.server.behaviors = []
        self.server.received = []
        self.server.release = threading.Event()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        self.api = ApiClient(self.url, "key")
        for target, name, value in (
            (api_client, "REQUEST_TIMEOUT", (0.3, 0.3)),
            (api_client, "RETRY_DELAY_SECONDS", 0),
            (file_client, "FILE_TIMEOUT", (0.3, 0.3)),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.server.release.set()
        self.server.shutdown()
        self.server.server_close()

    def test_lost_reply_to_a_status_call_is_sent_again(self):
        self.server.behaviors = [HANG]
        DreamClient(self.api).set_dream_processed("u", {"md5": "a"})
        self.assertEqual(
            self.server.received, [("POST", "/dream/u/status/processed", b'{"md5": "a"}')] * 2
        )

    def test_unavailable_backend_is_asked_again(self):
        self.server.behaviors = [UNAVAILABLE, UNAVAILABLE]
        self.api.get("/dream/u")
        self.assertEqual(len(self.server.received), 3)

    def test_gives_up_after_three_attempts(self):
        self.server.behaviors = [HANG] * 4
        with self.assertRaises(requests.exceptions.ReadTimeout):
            self.api.get("/dream/u")
        self.assertEqual(len(self.server.received), 3)

    def test_other_requests_stop_waiting_but_are_sent_once(self):
        for send in (self.api.post, self.api.put, self.api.delete):
            self.server.behaviors = [HANG]
            self.server.received.clear()
            with self.subTest(send.__name__), self.assertRaises(requests.exceptions.ReadTimeout):
                send("/playlist/p/add-item", {"uuid": "u"})
            self.assertEqual(len(self.server.received), 1)

    def test_upload_without_a_reply_fails(self):
        self.server.behaviors = [HANG]
        self.assertIsNone(FileClient(self.api)._upload_file_request(self.url, b"data"))

    def test_slow_upload_may_take_longer_than_the_timeout(self):
        self.server.behaviors = [SLOW_READ]
        part = bytes(30 * 1024 * 1024)
        started = time.time()
        etag = FileClient(self.api)._upload_file_request(self.url, part)
        self.assertGreater(time.time() - started, 1)
        self.assertEqual(etag, "tag")
        self.assertEqual(len(self.server.received[0][2]), len(part))


if __name__ == "__main__":
    unittest.main()
