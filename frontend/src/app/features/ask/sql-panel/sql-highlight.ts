/** Tiny SQL tokenizer for display. Returns tokens, rendered as text (never innerHTML). */

export type TokenKind =
  'keyword' | 'function' | 'string' | 'number' | 'comment' | 'operator' | 'plain';
export interface Token {
  text: string;
  kind: TokenKind;
}

const KEYWORDS = new Set(
  (
    'select from where group by order having limit offset join left right inner outer full cross on ' +
    'as and or not in is null like ilike between case when then else end with union all distinct ' +
    'asc desc nulls first last exists any interval true false over partition filter fetch only rows'
  ).split(' '),
);

const PATTERN =
  /(--[^\n]*)|('(?:[^']|'')*')|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)(?=\s*\()|([A-Za-z_][A-Za-z0-9_]*)|(->>|->|::|<=|>=|<>|!=|[=<>+\-*/%,;().])|(\s+)|(.)/gs;

export function highlightSql(sql: string): Token[] {
  const tokens: Token[] = [];
  for (const m of sql.matchAll(PATTERN)) {
    const [text, comment, str, num, fn, word, op] = m;
    const kind: TokenKind = comment
      ? 'comment'
      : str
        ? 'string'
        : num
          ? 'number'
          : fn
            ? KEYWORDS.has(fn.toLowerCase())
              ? 'keyword'
              : 'function'
            : word
              ? KEYWORDS.has(word.toLowerCase())
                ? 'keyword'
                : 'plain'
              : op
                ? 'operator'
                : 'plain';
    const last = tokens[tokens.length - 1];
    if (last && last.kind === kind && kind === 'plain') last.text += text;
    else tokens.push({ text, kind });
  }
  return tokens;
}
