# ho_ways.py - the map of ways: which square is next on the way from each square to the tour; for the PureMetal Forge demo SplatGarden (ho_hand.n64)
import heapq

DX, DZ = (0, 1, 1, 1, 0, -1, -1, -1), (1, 1, 0, -1, -1, -1, 0, 1)        # the eight ways on, from +z over +x
NONE, HERE = 65535, 16


def ways(side, free, wide, tour):
    """side x side squares. free(i, j): one can stand in the middle of it. wide(i, j): with room around. tour: {(i, j): the tour's picture that is near it}
    -> for each square, row by row (j, i): 0 to 7 the next one, HERE + picture on the tour, NONE where no way is known"""
    ok = {(i, j) for j in range(side) for i in range(side) if free(i, j)}
    room = {q for q in ok if wide(*q)}
    cost, out, heap = {}, [NONE] * (side * side), []
    for q, p in sorted(tour.items()):
        if q in ok:
            cost[q] = 0
            out[q[1] * side + q[0]] = HERE + p
            heap.append((0, q))
    heapq.heapify(heap)
    while heap:
        c, q = heapq.heappop(heap)
        if c > cost[q]:
            continue
        for k in range(8):               # from p one goes on to q
            p = q[0] - DX[k], q[1] - DZ[k]
            if p not in ok or k & 1 and ((p[0], q[1]) not in ok or (q[0], p[1]) not in ok):
                continue                 # (and not between two that are in the way)
            n = c + (7 if k & 1 else 5) * (1 if p in room else 8)
            if n < cost.get(p, 1 << 40):
                cost[p] = n
                out[p[1] * side + p[0]] = k
                heapq.heappush(heap, (n, p))
    for _ in range(2):                   # beside a wall the nearest square may be one that nobody can stand in
        was = dict(cost)
        for j in range(side):
            for i in range(side):
                if (i, j) not in cost:
                    c = [(was[i + DX[k], j + DZ[k]] + (7 if k & 1 else 5), k) for k in range(8) if (i + DX[k], j + DZ[k]) in was]
                    if c:
                        cost[i, j], out[j * side + i] = min(c)
    return out
