"""Top-K selection using a min-heap of size k (O(n log k))."""

import heapq
from typing import Any


def top_k_by_revenue(rows: list[dict[str, Any]], k: int, revenue_key: str = "total_revenue") -> list[dict[str, Any]]:
    """Return up to k rows with highest revenue_key, sorted descending."""
    if not rows:
        return []
    if k >= len(rows):
        return sorted(rows, key=lambda r: float(r[revenue_key]), reverse=True)

    heap: list[tuple[float, int, dict[str, Any]]] = []
    for i, row in enumerate(rows):
        rev = float(row[revenue_key])
        if len(heap) < k:
            heapq.heappush(heap, (rev, i, row))
        elif rev > heap[0][0]:
            heapq.heapreplace(heap, (rev, i, row))

    return [row for _, _, row in sorted(heap, key=lambda x: -x[0])]
