# Sudoku solver for 64-grid batches: bitmask candidates + trail undo, naked/hidden singles
# (hidden only at search depth <= 1), MRV branching. stdlib only.
import os, sys
from collections import deque

FULL = (1 << 9) - 1
PEERS = []
ROW = [0] * 81; COL = [0] * 81; BOX = [0] * 81
for i in range(81):
    r, c = divmod(i, 9)
    ROW[i] = r; COL[i] = c; BOX[i] = (r // 3) * 3 + c // 3
    s = set()
    for k in range(9):
        s.add(r * 9 + k); s.add(k * 9 + c)
    br, bc = r // 3 * 3, c // 3 * 3
    for dr in range(3):
        for dc in range(3):
            s.add((br + dr) * 9 + bc + dc)
    s.discard(i)
    PEERS.append(tuple(s))

# units as (cells, occ_array_kind, occ_index): kind 0=row, 1=col, 2=box
UNITS = []
for r in range(9):
    UNITS.append((tuple(r * 9 + c for c in range(9)), 0, r))
for c in range(9):
    UNITS.append((tuple(r * 9 + c for r in range(9)), 1, c))
for br in range(0, 9, 3):
    for bc in range(0, 9, 3):
        UNITS.append((tuple((br + dr) * 9 + bc + dc for dr in range(3) for dc in range(3)), 2, (br // 3) * 3 + bc // 3))

HIDDEN_IN_SEARCH = False  # hidden singles only at depth <= 1 (variant B)
# Hidden singles are only worth the unit scan at depth <= 1 (measured, cycle 132).

def solve_puzzle(line):
    board = bytearray(81)
    rows = [0] * 9; cols = [0] * 9; boxes = [0] * 9
    cand = [0] * 81
    empties = []
    for i, ch in enumerate(line[:81]):
        if ch == '0' or ch == '.':
            empties.append(i)
        else:
            v = ord(ch) - 49
            board[i] = v + 1
            rows[ROW[i]] |= 1 << v; cols[COL[i]] |= 1 << v; boxes[BOX[i]] |= 1 << v
    for i in empties:
        cand[i] = FULL & ~(rows[ROW[i]] | cols[COL[i]] | boxes[BOX[i]])
    rem = [len(empties)]

    def place(i, bit, trail, queue, trail2):
        board[i] = bit.bit_length()
        rows[ROW[i]] |= bit; cols[COL[i]] |= bit; boxes[BOX[i]] |= bit
        trail.append(i)
        rem[0] -= 1
        for p in PEERS[i]:
            if cand[p] & bit:
                trail2.append((p, bit))
                cand[p] &= ~bit
                if cand[p] == 0:
                    return False
                if cand[p] & (cand[p] - 1) == 0:
                    queue.append(p)
        return True

    def propagate(trail, trail2, hidden, queue=None):
        if queue is None:
            queue = deque(i for i in empties if board[i] == 0 and cand[i] and cand[i].bit_count() == 1)
        while True:
            while queue:
                i = queue.popleft()
                if board[i] or cand[i].bit_count() != 1:
                    continue
                if not place(i, cand[i], trail, queue, trail2):
                    return False
            if not hidden:
                return True
            found = False
            for cells, kind, uidx in UNITS:
                if kind == 0:
                    avail = FULL & ~rows[uidx]
                elif kind == 1:
                    avail = FULL & ~cols[uidx]
                else:
                    avail = FULL & ~boxes[uidx]
                m = avail
                while m:
                    b = m & -m; m ^= b
                    occ = -1; cnt = 0
                    for i in cells:
                        if board[i] == 0 and cand[i] & b:
                            occ = i; cnt += 1
                            if cnt > 1:
                                break
                    if cnt == 1 and cand[occ] != b:
                        if not place(occ, b, trail, queue, trail2):
                            return False
                        found = True
            if not found:
                return True

    def undo(trail, trail2, mark, mark2):
        while len(trail) > mark:
            i = trail.pop()
            bit = 1 << (board[i] - 1)
            rows[ROW[i]] ^= bit; cols[COL[i]] ^= bit; boxes[BOX[i]] ^= bit
            board[i] = 0
            rem[0] += 1
        while len(trail2) > mark2:
            p, bit = trail2.pop()
            cand[p] |= bit

    def dfs(trail, trail2, depth=0):
        if rem[0] == 0:
            return True
        best = -1; best_cnt = 10; best_mask = 0
        for i in empties:
            if board[i] == 0:
                cnt = cand[i].bit_count()
                if cnt < best_cnt:
                    best_cnt = cnt; best = i; best_mask = cand[i]
                    if cnt <= 2:
                        break
        if best < 0 or best_cnt == 0:
            return False
        mark = len(trail); mark2 = len(trail2)
        m = best_mask
        while m:
            bit = m & -m; m ^= bit
            q = deque()
            if place(best, bit, trail, q, trail2) and propagate(trail, trail2, depth <= 1, q):
                if dfs(trail, trail2, depth + 1):
                    return True
            undo(trail, trail2, mark, mark2)
        return False

    trail = []; trail2 = []
    if propagate(trail, trail2, hidden=True):
        dfs(trail, trail2)
    return "".join(chr(b + 48) for b in board)  # solved board as 81 digits

def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if os.path.isdir(in_dir):
        for name in sorted(os.listdir(in_dir)):
            if not name.endswith(".in"):
                continue
            with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
                lines = [ln.strip() for ln in fh if ln.strip()]
            os.makedirs(out_dir, exist_ok=True)
            with open(os.path.join(out_dir, name[:-3] + ".out"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(solve_puzzle(ln) for ln in lines) + "\n")
        return
    data = sys.stdin.read()
    lines = [ln.strip() for ln in data.splitlines() if ln.strip()]
    sys.stdout.write("\n".join(solve_puzzle(ln) for ln in lines) + "\n")

if __name__ == "__main__":
    main()
