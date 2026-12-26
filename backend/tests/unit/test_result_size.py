from erp_ask.sql.result_size import MAX_CELL_CHARS, fit_rows


def test_normal_rows_are_untouched() -> None:
    rows = [("a", 1, None), ("b", 2.5, {"k": "v"})]
    assert fit_rows(rows) == (rows, False)


def test_long_cells_are_shortened_and_the_total_is_capped() -> None:
    kept, cut = fit_rows([("x" * 50_000,)])
    assert len(str(kept[0][0])) == MAX_CELL_CHARS + 1 and not cut
    kept, cut = fit_rows([("x" * 9_000,)] * 1_000)
    assert cut and 0 < len(kept) < 1_000
