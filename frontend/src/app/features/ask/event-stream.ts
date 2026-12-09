/** Typed wrapper over EventSource for /api/questions/{id}/events (docs/05-api-spec.md). */

export type StageName = 'retrieving' | 'generating' | 'validating' | 'executing' | 'summarizing';
export interface TableRef {
  name: string;
  score: number;
  reason: string;
}
export interface ResultColumn {
  name: string;
  type: 'number' | 'text' | 'date' | 'boolean' | 'json';
}

export interface PipelineEvents {
  stage: { stage: StageName; attempt: number };
  retrieval: { tables: TableRef[]; rules: unknown[]; examples: number };
  sql: { sql: string; attempt: number };
  retry: { attempt: number; reason: string };
  result: { columns: ResultColumn[]; rows: unknown[][]; row_count: number; truncated: boolean };
  answer: {
    summary: string;
    assumptions: string[];
    cost_inr: number;
    tokens: { prompt: number; completion: number };
    latency_ms: number;
  };
  error: { code: string; message: string; stage: StageName | null };
  done: { status: 'answered' | 'refused' | 'failed' };
}
export type PipelineEventType = keyof PipelineEvents;
export type EventHandler = <K extends PipelineEventType>(type: K, data: PipelineEvents[K]) => void;

const TYPES: PipelineEventType[] = [
  'stage',
  'retrieval',
  'sql',
  'retry',
  'result',
  'answer',
  'error',
  'done',
];

/** Opens the stream; the browser reconnects with Last-Event-ID and the server replays. */
export function openQuestionStream(
  questionId: string,
  onEvent: EventHandler,
  factory: (url: string) => EventSource = (url) => new EventSource(url),
): () => void {
  const source = factory(`/api/questions/${questionId}/events`);
  for (const type of TYPES) {
    source.addEventListener(type, (message) => {
      const data = JSON.parse((message as MessageEvent<string>).data);
      onEvent(type, data);
      if (type === 'done') source.close();
    });
  }
  source.onerror = () => {
    // Transient drops reconnect on their own; CLOSED means the server refused (e.g. 401/404).
    if (source.readyState === EventSource.CLOSED) {
      onEvent('error', { code: 'stream_closed', message: 'Lost the connection.', stage: null });
    }
  };
  return () => source.close();
}
