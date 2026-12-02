import json
import threading

import httpx

from chainshield.dashboard.release.continuity import scan
from chainshield.knowledge.luna_provider import KEY_ENDPOINT, key_budget
from chainshield.knowledge.providers import ENDPOINT, response_diagnostics, strict_json
from chainshield.services.types import ServiceFault

MODEL = 'openai/gpt-6-luna'
MAX_CALLS = 40
MAX_BYTES = 60000


class Luna:
    def __init__(self, key, transport=None, calls=0, cost=0.0):
        if not isinstance(key, str) or not 16 <= len(key) <= 512 or any(ord(c) < 33 or ord(c) > 126 for c in key):
            raise ServiceFault('PROVIDER_KEY', 'That does not look like an OpenRouter key')
        if transport is not None and not isinstance(transport, httpx.MockTransport):
            raise ValueError('MockTransport only')
        self._key, self._transport, self._lock = key, transport, threading.Lock()
        self.calls, self.cost = calls, cost

    def __repr__(self):
        return '<Luna credentials=redacted>'

    def verify(self):
        try:
            with httpx.Client(timeout=20, transport=self._transport, trust_env=False, follow_redirects=False) as client:
                key_budget(self._send(client, 'GET', KEY_ENDPOINT).get('data'))
        except httpx.HTTPError:
            raise ServiceFault('PROVIDER_NETWORK', 'the AI service could not be reached') from None

    def close(self):
        self._key = ''

    def _send(self, client, method, url, **kwargs):
        response = client.request(method, url, headers={'Authorization': 'Bearer ' + self._key}, **kwargs)
        if len(response.content) > 262144:
            raise ServiceFault('PROVIDER_RESPONSE_LIMIT', 'The AI reply was too large')
        try:
            data = strict_json(response.text)
        except Exception:
            raise ServiceFault('PROVIDER_RESPONSE', 'The AI service sent an unreadable reply') from None
        if response.status_code in (401, 402, 403):
            raise ServiceFault('PROVIDER_AUTH', f'the key was refused (HTTP {response.status_code})')
        if response.status_code != 200:
            raise ServiceFault('PROVIDER_HTTP', f'the AI service refused the request (HTTP {response.status_code})')
        return data

    def chat(self, messages, tools, choice='auto'):
        with self._lock:
            if not self._key:
                raise ServiceFault('PROVIDER_CLOSED', 'AI is turned off')
            if self.calls >= MAX_CALLS:
                raise ServiceFault('PROVIDER_CALL_LIMIT', f'all {MAX_CALLS} AI calls for this session are used')
            try:
                scan([m.get('content') or '' for m in messages if m.get('role') == 'user'])
            except ServiceFault:
                raise ServiceFault('PROVIDER_INPUT', 'remove anything that looks like a password or key and try again') from None
            body = {'model': MODEL, 'messages': messages, 'tools': tools, 'tool_choice': choice, 'max_tokens': 1200,
                    'reasoning': {'effort': 'none'},
                    'provider': {'require_parameters': True, 'allow_fallbacks': False, 'data_collection': 'deny',
                                 'max_price': {'prompt': 0.1, 'completion': 0.5, 'request': 0}}}
            if len(json.dumps(body).encode()) > MAX_BYTES:
                raise ServiceFault('PROVIDER_INPUT_LIMIT', 'the conversation is too long; start a new chat')
            try:
                with httpx.Client(timeout=40, transport=self._transport, trust_env=False, follow_redirects=False) as client:
                    key_budget(self._send(client, 'GET', KEY_ENDPOINT).get('data'))
                    self.calls += 1
                    data = self._send(client, 'POST', ENDPOINT, json=body)
            except httpx.TimeoutException:
                raise ServiceFault('PROVIDER_TIMEOUT', 'the AI service timed out') from None
            except httpx.HTTPError:
                raise ServiceFault('PROVIDER_NETWORK', 'the AI service could not be reached') from None
            cost = response_diagnostics(data).get('reported_cost_usd')
            if type(cost) not in (int, float) or cost < 0:
                raise ServiceFault('PROVIDER_USAGE', 'the AI service did not report its cost')
            self.cost += cost
            if cost > 0.01:
                raise ServiceFault('PROVIDER_COST', 'one AI call cost more than USD 0.01, so it was stopped')
            choices = data.get('choices') or []
            if len(choices) != 1:
                raise ServiceFault('PROVIDER_RESPONSE', 'the AI service sent no answer')
            return choices[0].get('message') or {}
