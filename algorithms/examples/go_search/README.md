# go_search

Бинарный поиск на Go: точное совпадение, `LowerBound`/`UpperBound`, переполнение середины.
Табличные тесты, property-тест против `sort.SearchInts` и `slices.BinarySearch`, бенчмарки `testing.B`.
Заметка: [binary-search.md](../../binary-search.md).

```bash
go test ./...
go test -run '^$' -bench=. -benchtime=200ms ./...
```
