# Fast exact Sudoku solver for 64-puzzle batch files. Candidate bitmasks,
# trail-based undo, naked singles plus hidden singles at shallow depth,
# most-constrained-cell branching. Python standard library only.
import os, sys
from collections import deque

MASK_ALL = (1 << 9) - 1
ROW_OF = [i // 9 for i in range(81)]
COL_OF = [i % 9 for i in range(81)]
BOX_OF = [(i // 27) * 3 + (i % 9) // 3 for i in range(81)]

def _peer_list():
    out = []
    for i in range(81):
        r, c = ROW_OF[i], COL_OF[i]
        s = {r * 9 + k for k in range(9)} | {k * 9 + c for k in range(9)}
        br, bc = r - r % 3, c - c % 3
        s |= {(br + dr) * 9 + bc + dc for dr in range(3) for dc in range(3)}
        s.discard(i)
        out.append(tuple(s))
    return out

PEERS = _peer_list()

def _unit_list():
    units = []
    for r in range(9):
        units.append((tuple(r * 9 + c for c in range(9)), 0, r))
    for c in range(9):
        units.append((tuple(r * 9 + c for r in range(9)), 1, c))
    for br in (0, 3, 6):
        for bc in (0, 3, 6):
            units.append((tuple((br + dr) * 9 + bc + dc
                                for dr in range(3) for dc in range(3)), 2,
                          (br // 3) * 3 + bc // 3))
    return units

UNITS = _unit_list()

def crack(puzzle):
    grid = bytearray(81)
    used_row = [0] * 9
    used_col = [0] * 9
    used_box = [0] * 9
    open_cells = []
    for idx, ch in enumerate(puzzle[:81]):
        if ch in "0.":
            open_cells.append(idx)
        else:
            d = ord(ch) - 49
            grid[idx] = d + 1
            used_row[ROW_OF[idx]] |= 1 << d
            used_col[COL_OF[idx]] |= 1 << d
            used_box[BOX_OF[idx]] |= 1 << d
    possible = [0] * 81
    for idx in open_cells:
        possible[idx] = MASK_ALL & ~(used_row[ROW_OF[idx]]
                                     | used_col[COL_OF[idx]]
                                     | used_box[BOX_OF[idx]])
    remaining = [len(open_cells)]

    def put(idx, bit, log, queue, log2):
        grid[idx] = bit.bit_length()
        used_row[ROW_OF[idx]] |= bit
        used_col[COL_OF[idx]] |= bit
        used_box[BOX_OF[idx]] |= bit
        log.append(idx)
        remaining[0] -= 1
        for peer in PEERS[idx]:
            _pp = possible[peer]
            if _pp & bit:
                log2.append((peer, bit))
                _pp &= ~bit
                possible[peer] = _pp
                if not _pp:
                    return False
                if _pp & (_pp - 1) == 0:
                    queue.append(peer)
        return True

    def propagate(log, log2, hidden, queue=None):
        if queue is None:
            queue = deque(c for c in open_cells
                          if not grid[c] and possible[c]
                          and possible[c].bit_count() == 1)
        while True:
            while queue:
                idx = queue.popleft()
                if grid[idx] or possible[idx].bit_count() != 1:
                    continue
                if not put(idx, possible[idx], log, queue, log2):
                    return False
            if not hidden:
                return True
            progressed = False
            for cells, kind, uid in UNITS:
                if kind == 0:
                    free = MASK_ALL & ~used_row[uid]
                elif kind == 1:
                    free = MASK_ALL & ~used_col[uid]
                else:
                    free = MASK_ALL & ~used_box[uid]
                rest = free
                while rest:
                    bit = rest & -rest
                    rest ^= bit
                    holder = -1
                    hits = 0
                    for idx in cells:
                        if not grid[idx] and possible[idx] & bit:
                            holder = idx
                            hits += 1
                            if hits > 1:
                                break
                    if hits == 1 and possible[holder] != bit:
                        if not put(holder, bit, log, queue, log2):
                            return False
                        progressed = True
            if not progressed:
                return True
            while queue:
                idx = queue.popleft()
                if grid[idx] or possible[idx].bit_count() != 1:
                    continue
                if not put(idx, possible[idx], log, queue, log2):
                    return False
            return True

    def backtrack(log, log2, mark, mark2):
        while len(log) > mark:
            idx = log.pop()
            bit = 1 << (grid[idx] - 1)
            used_row[ROW_OF[idx]] ^= bit
            used_col[COL_OF[idx]] ^= bit
            used_box[BOX_OF[idx]] ^= bit
            grid[idx] = 0
            remaining[0] += 1
        while len(log2) > mark2:
            peer, bit = log2.pop()
            possible[peer] |= bit

    def search(log, log2, depth=0):
        if remaining[0] == 0:
            return True
        target = -1
        target_bits = 0
        worst = 10
        for idx in open_cells:
            if not grid[idx]:
                n = possible[idx].bit_count()
                if n < worst:
                    worst = n
                    target = idx
                    target_bits = possible[idx]
                    if n <= 2:
                        break
        if target < 0 or worst == 0:
            return False
        mark = len(log)
        mark2 = len(log2)
        trial = target_bits
        while trial:
            bit = trial & -trial
            trial ^= bit
            fresh = deque()
            if put(target, bit, log, fresh, log2) and propagate(
                    log, log2, depth <= 1, fresh):
                if search(log, log2, depth + 1):
                    return True
            backtrack(log, log2, mark, mark2)
        return False

    log = []
    log2 = []
    if propagate(log, log2, hidden=True):
        search(log, log2)
    return "".join(chr(b + 48) for b in grid)  # solved board, 81 digits

def main():
    src = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    dst = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if os.path.isdir(src):
        for name in sorted(os.listdir(src)):
            if not name.endswith(".in"):
                continue
            with open(os.path.join(src, name), "r", encoding="utf-8") as fh:
                rows = [ln.strip() for ln in fh if ln.strip()]
            os.makedirs(dst, exist_ok=True)
            with open(os.path.join(dst, name[:-3] + ".out"),
                      "w", encoding="utf-8") as fh:
                fh.write("\n".join(crack(ln) for ln in rows) + "\n")
        return
    payload = sys.stdin.read()
    rows = [ln.strip() for ln in payload.splitlines() if ln.strip()]
    sys.stdout.write("\n".join(crack(ln) for ln in rows) + "\n")

if __name__ == "__main__":
    main()
