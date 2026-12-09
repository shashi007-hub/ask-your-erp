import { PipelineEventType, openQuestionStream } from './event-stream';

class FakeSource {
  static readonly CLOSED = 2;
  readyState = 1;
  onerror: (() => void) | null = null;
  readonly listeners = new Map<string, (m: MessageEvent<string>) => void>();
  addEventListener(type: string, fn: (m: MessageEvent<string>) => void): void {
    this.listeners.set(type, fn);
  }
  close(): void {
    this.readyState = FakeSource.CLOSED;
  }
  send(type: string, data: object): void {
    this.listeners.get(type)?.({ data: JSON.stringify(data) } as MessageEvent<string>);
  }
}

describe('openQuestionStream', () => {
  it('parses typed events and closes itself after done', () => {
    const source = new FakeSource();
    const seen: [PipelineEventType, unknown][] = [];
    let url = '';
    openQuestionStream(
      'q1',
      (type, data) => seen.push([type, data]),
      (u) => {
        url = u;
        return source as unknown as EventSource;
      },
    );

    source.send('sql', { sql: 'SELECT 1', attempt: 1 });
    source.send('done', { status: 'answered' });

    expect(url).toBe('/api/questions/q1/events');
    expect(seen).toEqual([
      ['sql', { sql: 'SELECT 1', attempt: 1 }],
      ['done', { status: 'answered' }],
    ]);
    expect(source.readyState).toBe(FakeSource.CLOSED);
  });
});
