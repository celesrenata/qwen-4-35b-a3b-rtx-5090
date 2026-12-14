"""Topological ordering of a directed graph given as {node: [successors]}."""


class CycleError(Exception):
    pass


def topo_sort(graph):
    """Return nodes so every edge u->v has u before v. Ties are broken alphabetically.

    Raises CycleError if the graph has a cycle.
    """
    nodes = set(graph)
    for succs in graph.values():
        nodes.update(succs)
    indegree = {n: 0 for n in nodes}
    for succs in graph.values():
        for v in succs:
            indegree[v] += 1
    ready = sorted(n for n in nodes if indegree[n] == 0)
    order = []
    while ready:
        node = ready.pop(0)
        order.append(node)
        for v in graph.get(node, []):
            indegree[v] -= 1
            if indegree[v] == 0:
                ready.append(v)
        ready.sort()
    if len(order) != len(nodes):
        raise CycleError("cycle detected")
    return order
