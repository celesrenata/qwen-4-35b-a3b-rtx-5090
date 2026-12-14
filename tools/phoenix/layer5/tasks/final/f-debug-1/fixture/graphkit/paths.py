"""Shortest paths on weighted graphs {node: {neighbor: weight}}."""
import heapq


def shortest_path(graph, start, goal):
    """Return (distance, [nodes]) for the cheapest path, or None if unreachable."""
    best = {start: 0}
    prev = {}
    heap = [(0, start)]
    done = set()
    while heap:
        dist, node = heapq.heappop(heap)
        if node in done:
            continue
        done.add(node)
        if node == goal:
            path = [node]
            while node in prev:
                node = prev[node]
                path.append(node)
            return dist, path[::-1]
        for nxt, weight in graph.get(node, {}).items():
            cand = dist + weight
            if nxt not in best or cand < best[nxt]:
                best[nxt] = cand
                prev[nxt] = node
                heapq.heappush(heap, (cand, nxt))
    return None
