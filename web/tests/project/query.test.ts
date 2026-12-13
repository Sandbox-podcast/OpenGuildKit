import { describe, expect, it, vi } from 'vitest';
import { detectSession, run, UncertainWriteError } from '@/project/api';
import { forget, load, peek } from '@/project/query';

describe('cache of the local API', () => {
  /** Issue #467: every key typed in a field left an entry in the cache, which has no eviction. */
  it('drops an entry nobody shows any more', async () => {
    await load('test:typed:a', async () => 'answer');
    expect(peek('test:typed:a')?.data).toBe('answer');
    forget('test:typed:a');
    expect(peek('test:typed:a')).toBeUndefined();
  });

  /** Issue #467: the answer to a question a person had already changed came back into the cache. */
  it('does not bring back an entry that was forgotten while its request was in flight', async () => {
    let finish!: (value: unknown) => void;
    const pending = load(
      'test:typed:b',
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    expect(peek('test:typed:b')?.loading).toBe(true);
    forget('test:typed:b');
    finish('late answer');
    await pending;
    expect(peek('test:typed:b')).toBeUndefined();
  });

  it('does not bring back a forgotten entry whose request failed either', async () => {
    let fail!: (reason: Error) => void;
    const pending = load(
      'test:typed:c',
      () =>
        new Promise((_, reject) => {
          fail = reject;
        }),
    );
    forget('test:typed:c');
    fail(new Error('server stopped'));
    await pending;
    expect(peek('test:typed:c')).toBeUndefined();
  });
});

it('Issue #688: a lost write response is never retried, but a read can recover', async () => {
  const write = ['task', 'new', 'Update the login page'];
  const session = { app: 'openguildkit-ui', token: 'test' };
  const writes: string[][] = [];
  let reads = 0;
  vi.stubGlobal(
    'fetch',
    vi.fn(async (_url: string, init?: RequestInit) => {
      if (!init?.body) return Response.json(session);
      const { argv } = JSON.parse(String(init.body));
      if (argv[1] === 'new') {
        writes.push(argv);
        if (writes.length === 1) throw new TypeError('response lost after write');
        if (writes.length === 3) return new Response('{"code":');
      } else if (++reads === 1) {
        throw new TypeError('read connection lost');
      }
      return Response.json({ code: 0 });
    }),
  );
  try {
    await detectSession();
    await expect(run(write)).rejects.toBeInstanceOf(UncertainWriteError);
    expect(writes).toEqual([write]);
    await run(write);
    expect(writes).toEqual([write, write]);
    const named = [...write, '--id', 'login'];
    await expect(run(named)).rejects.toBeInstanceOf(UncertainWriteError);
    expect(writes).toEqual([write, write, named]);
    await expect(run(['task', 'list'], undefined, { readOnly: true })).resolves.toMatchObject({ code: 0 });
    expect(reads).toBe(2);
  } finally {
    vi.unstubAllGlobals();
  }
});
