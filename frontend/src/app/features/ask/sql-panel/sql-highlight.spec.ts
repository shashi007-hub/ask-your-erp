import { highlightSql } from './sql-highlight';

describe('highlightSql', () => {
  it('classifies keywords, functions, strings, numbers and comments', () => {
    const kinds = highlightSql("SELECT count(*) FROM t WHERE s = 'it''s' LIMIT 5 -- x")
      .filter((t) => t.text.trim())
      .map((t) => `${t.kind}:${t.text.trim()}`);
    expect(kinds).toContain('keyword:SELECT');
    expect(kinds).toContain('function:count');
    expect(kinds).toContain("string:'it''s'");
    expect(kinds).toContain('number:5');
    expect(kinds).toContain('comment:-- x');
  });

  it('keeps every character, so the copy and the display match', () => {
    const sql = "WITH a AS (SELECT name->>'en_US' n FROM p) SELECT * FROM a;";
    expect(
      highlightSql(sql)
        .map((t) => t.text)
        .join(''),
    ).toBe(sql);
  });
});
