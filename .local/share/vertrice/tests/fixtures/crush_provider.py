"""A loopback OpenAI-compatible provider for tests of real Crush. Each POST to
/v1/chat/completions is recorded in server.records; requests for model
fixture-main play server.sequence, one (tool, arguments) call per request,
then answer FIXTURE_COMPLETE. Other paths and methods are refused and counted
(server.unexpected, server.blocked)."""
import http.server
import json


class Provider(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reject(self):
        self.server.blocked += 1
        try:
            self.send_error(403)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_CONNECT(self):
        self.reject()

    def do_GET(self):
        self.reject()

    def do_POST(self):
        if self.path != '/v1/chat/completions':
            self.server.unexpected.append(self.path)
            self.send_error(403)
            return
        length = int(self.headers.get('Content-Length', '0'))
        if not 0 < length < 4000000:
            self.send_error(413)
            return
        request = json.loads(self.rfile.read(length))
        self.server.records.append(request)
        tool = None
        if request['model'] == 'fixture-main':
            self.server.steps += 1
            step = self.server.steps
            if step <= len(self.server.sequence):
                name, args = self.server.sequence[step - 1]
                tool = {'index': 0, 'id': 'probe_' + str(step), 'type': 'function',
                        'function': {'name': name, 'arguments': json.dumps(args)}}
        delta = {'tool_calls': [tool]} if tool else {'content': 'FIXTURE_COMPLETE'}
        chunk = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000,
                 'model': request['model'], 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
        end = dict(chunk, choices=[{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls' if tool else 'stop'}])
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        try:
            for item in (chunk, end):
                self.wfile.write(('data: ' + json.dumps(item) + '\n\n').encode())
            self.wfile.write(b'data: [DONE]\n\n')
        except (BrokenPipeError, ConnectionResetError):
            pass
