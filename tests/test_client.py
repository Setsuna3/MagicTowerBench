"""Test the public API client without any live requests."""

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import standard_client as agent


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(
            seconds=30,
            model="test",
            base_url="http://127.0.0.1:1234/v1",
            key_env=None,
            allow_remote=False,
            max_tokens=None,
            temperature=None,
            effort="high",
        )

    def test_history(self):
        client = MagicMock()
        conn = client.return_value
        res = conn.getresponse.return_value
        res.status = 200
        res.read.return_value = json.dumps(
            {
                "choices": [
                    {"message": {"content": "SUBMIT", "reasoning_content": "ignored"}}
                ]
            }
        ).encode()
        with patch.object(agent.http.client, "HTTPConnection", client):
            with agent.standard(self.args, system="test") as ask:
                ask("puzzle")
                ask("feedback")
        requests = conn.request.call_args_list
        self.assertEqual(requests[0].args[:2], ("POST", "/v1/chat/completions"))
        step = json.loads(requests[1].args[2])
        self.assertEqual(
            [m["role"] for m in step["messages"]],
            ["system", "user", "assistant", "user"],
        )
        self.assertNotIn("ignored", str(step))
        self.assertNotIn("Authorization", requests[0].args[3])

    def test_address(self):
        for base in [
            "https://example.org/v1",
            "http://example.org/v1",
            "http://username:password@localhost/v1",
            "http://localhost/v1?secret=1",
        ]:
            self.args.base_url = base
            with self.assertRaises(agent.RunError), agent.standard(self.args):
                self.fail("Unexpected remote access")

    def test_no_injected_prompt(self):
        with patch.object(agent.http.client, "HTTPConnection") as client:
            conn = client.return_value
            res = conn.getresponse.return_value
            res.status = 200
            res.read.return_value = b'{"choices":[{"message":{"content":"done"}}]}'
            with agent.standard(self.args) as ask:
                ask("puzzle")
            body = json.loads(conn.request.call_args.args[2])
            self.assertEqual(body["messages"], [dict(role="user", content="puzzle")])
            self.assertEqual(body["reasoning_effort"], "high")
