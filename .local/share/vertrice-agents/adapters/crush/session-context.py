import json
import os
import sys
import uuid


LIMIT = 65536


def context(data, session):
    if len(data) > LIMIT:
        return {}
    try:
        payload = json.loads(data)
        if not isinstance(payload, dict) or payload.get('tool_name') != 'bash':
            return {}
        tool = payload.get('tool_input')
        if not isinstance(tool, dict) or tool.get('command') != 'vertrice-agents --help':
            return {}
        identity = payload.get('session_id')
        if not isinstance(identity, str) or identity != session or str(uuid.UUID(identity)) != identity:
            return {}
    except (ValueError, UnicodeError, RecursionError):
        return {}
    return {'context': 'Native Crush session ACTOR=' + identity + '. '
            'UUID identity only: attached-client PID propagation is unsupported; PID ownership is unchecked. '
            'This context does not set environment variables, establish a live claim, or authorize task mutations.'}


def main():
    data = sys.stdin.buffer.read(LIMIT + 1)
    print(json.dumps(context(data, os.environ.get('CRUSH_SESSION_ID'))))


if __name__ == '__main__':
    main()
