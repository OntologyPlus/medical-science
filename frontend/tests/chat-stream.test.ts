import { afterEach, expect, test, vi } from 'vitest';
import { sendMessage } from '../src/api/chat';

afterEach(() => vi.unstubAllGlobals());

function response(parts: string[]) {
  return new Response(new ReadableStream({
    start(controller) {
      for (const text of parts) controller.enqueue(new TextEncoder().encode(text));
      controller.close();
    },
  }), { headers: { 'Content-Type': 'text/event-stream' } });
}

async function collect(stream: AsyncIterable<string>) {
  const values = [];
  for await (const value of stream) values.push(value);
  return values;
}

function mockFetch(fn: typeof fetch) {
  vi.stubGlobal('localStorage', { getItem: (key: string) => key === 'access_token' ? 'test-session' : null });
  vi.stubGlobal('fetch', vi.fn(fn));
}

test('joins split SSE packets and keeps citation metadata out of the answer', async () => {
  const onSources = vi.fn();
  mockFetch(async (_url, options) => {
    expect(options?.headers).toMatchObject({ Authorization: 'Bearer test-session' });
    return response(['data: [SOUR', 'CES][{"document_id":1,"chunk_id":2}]\n\n',
      'data: {"content":"依据资料 [citation:2]"}\n\n', 'data:[DONE]\n\n']);
  });
  await expect(collect(sendMessage(1, 1, 'Question', onSources))).resolves.toEqual(['依据资料 [citation:2]']);
  expect(onSources).toHaveBeenCalledWith([{ document_id: 1, chunk_id: 2 }]);
});

test.each(['data:', 'data: '])('rejects SSE error events prefixed with %j', async prefix => {
  mockFetch(async () => response([prefix + '[ERROR]Access revoked\n\n']));
  await expect(collect(sendMessage(1, 1, 'Question'))).rejects.toThrow('Access revoked');
});

test('rejects a connection closed before DONE', async () => {
  mockFetch(async () => response(['data: {"content":"partial"}\n\n']));
  await expect(collect(sendMessage(1, 1, 'Question'))).rejects.toThrow('before completion');
});

test('stopping passes the abortion signal through to the HTTP stream', async () => {
  const controller = new AbortController();
  mockFetch(async (_url, options) => {
    expect(options?.signal).toBe(controller.signal);
    return new Response(new ReadableStream({
      start(stream) {
        const abort = () => stream.error(options?.signal?.reason);
        options?.signal?.addEventListener('abort', abort, { once: true });
        stream.enqueue(new TextEncoder().encode('data: {"content":"partial"}\n\n'));
      },
    }));
  });
  const stream = sendMessage(1, 1, 'Question', undefined, controller.signal);
  await expect(stream.next()).resolves.toMatchObject({ value: 'partial' });
  controller.abort();
  await expect(stream.next()).rejects.toMatchObject({ name: 'AbortError' });
});
