import { beforeEach, describe, expect, it, vi } from 'vitest'

import { JsonRpcGatewayClient } from './json-rpc-gateway'

// A Hermes from before the pet → companion rename serves the mascot as `pet.*` and broadcasts
// `pet.changed`; a current one serves both names. The fake server answers like the older one.
class FakeWebSocket extends EventTarget {
  static instances: FakeWebSocket[] = []
  readyState = 0
  sent: Array<{ id: string; method: string; params: Record<string, unknown> }> = []
  url: string

  constructor(url: string) {
    super()
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(data: string): void {
    this.sent.push(JSON.parse(data))
  }

  close(): void {
    this.readyState = 3
    this.dispatchEvent(new CloseEvent('close'))
  }

  open(): void {
    this.readyState = 1
    this.dispatchEvent(new Event('open'))
  }

  serverFrame(obj: unknown): void {
    this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(obj) }))
  }

  /** Answer every not-yet-answered request the way a pre-rename backend does. */
  answerAsPreRename(answered: Set<string>): void {
    for (const frame of this.sent) {
      if (answered.has(frame.id) || !frame.id) {
        continue
      }

      answered.add(frame.id)

      if (frame.method === 'pet.gallery') {
        this.serverFrame({ jsonrpc: '2.0', id: frame.id, result: { enabled: true, active: 'boba', pets: [{ slug: 'boba' }] } })
      } else if (frame.method.startsWith('companion.')) {
        this.serverFrame({ jsonrpc: '2.0', id: frame.id, error: { code: -32601, message: `unknown method: ${frame.method}` } })
      }
    }
  }
}

async function connected(): Promise<{ client: JsonRpcGatewayClient; sock: FakeWebSocket }> {
  const client = new JsonRpcGatewayClient({
    socketFactory: url => new FakeWebSocket(url) as unknown as WebSocket,
    heartbeatIntervalMs: 0,
    heartbeatDeadlineMs: 0,
    connectTimeoutMs: 1000
  })

  const pending = client.connect('ws://x')
  const sock = FakeWebSocket.instances.at(-1)!
  sock.open()
  await pending

  return { client, sock }
}

describe('companion RPCs against a backend from before the rename', () => {
  beforeEach(() => {
    FakeWebSocket.instances = []
  })

  it('falls back to the pet.* name and hands the caller the companion shape', async () => {
    const { client, sock } = await connected()
    const answered = new Set<string>()

    const gallery = client.request<{ companions?: Array<{ slug: string }> }>('companion.gallery', {})
    await vi.waitFor(() => expect(sock.sent.some(f => f.method === 'companion.gallery')).toBe(true))
    sock.answerAsPreRename(answered)
    await vi.waitFor(() => expect(sock.sent.some(f => f.method === 'pet.gallery')).toBe(true))
    sock.answerAsPreRename(answered)

    await expect(gallery).resolves.toEqual({ enabled: true, active: 'boba', companions: [{ slug: 'boba' }] })
  })

  it('then hears that backend’s pet.changed as companion.changed', async () => {
    const { client, sock } = await connected()
    const answered = new Set<string>()
    const heard: unknown[] = []
    client.on('companion.changed', event => void heard.push(event.payload))

    sock.serverFrame({ jsonrpc: '2.0', method: 'event', params: { type: 'pet.changed', payload: { enabled: true } } })
    expect(heard).toEqual([]) // not yet known to predate the rename: a current backend sends both names

    const gallery = client.request('companion.gallery', {})
    await vi.waitFor(() => expect(sock.sent.length).toBeGreaterThan(0))
    sock.answerAsPreRename(answered)
    await vi.waitFor(() => expect(sock.sent.some(f => f.method === 'pet.gallery')).toBe(true))
    sock.answerAsPreRename(answered)
    await gallery

    sock.serverFrame({ jsonrpc: '2.0', method: 'event', params: { type: 'pet.changed', payload: { enabled: false } } })
    expect(heard).toEqual([{ enabled: false }])
  })
})
