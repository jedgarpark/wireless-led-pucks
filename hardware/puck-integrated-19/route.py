#!/usr/bin/env python3
"""Autoroute the 19-pixel integrated puck with Freerouting: export Specctra DSN, run the router, import the SES.

Run with KiCad's bundled Python (pcbnew), e.g. ./kpy route.py ...:
  route.py export <dsn>          write the DSN (net classes from the .kicad_pro)
  route.py import <ses>          load the routed session into puck-integrated-19.kicad_pcb, refill zones, save
Freerouting (CLI build, v2.6.0) runs between the two:  freerouting-cli -de <dsn> -do <ses> -mp 20

The routed session is kept as puck-integrated-19.ses, so the board rebuilds without the router:
  gen_board.py && route.py import puck-integrated-19.ses
(re-route whenever placement changes). Import also adds GND stitching vias and refills the pours.
"""
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "puck-integrated-19.kicad_pcb")

MM = pcbnew.FromMM

def add_via(board, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(drill)); v.SetNet(net)
    board.Add(v)
    return v

def stitch(board, step=4.0, r_max=44.0, margin=0.9):
    """GND stitching vias on a grid wherever both GND pours are solid around the spot (and vias are allowed)."""
    import math
    gnd = board.FindNet("GND")
    fills = {}
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != gnd.GetNetCode():
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if z.IsOnLayer(layer):
                fills[layer] = z.GetFilledPolysList(layer)
    keepouts = [z for z in board.Zones() if z.GetIsRuleArea() and (z.GetDoNotAllowVias() or (getattr(z, "GetDoNotAllowZoneFills", None) or z.GetDoNotAllowCopperPour)())]
    ox, oy = MM(100), MM(100)
    holes = [(t.GetPosition().x, t.GetPosition().y, MM(1.2)) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    holes += [(p.GetPosition().x, p.GetPosition().y, p.GetDrillSize().x // 2 + MM(1.0))
              for fp in board.GetFootprints() for p in fp.Pads() if p.HasHole()]
    n = 0
    k = int(r_max // step)
    for i in range(-k, k + 1):
        for j in range(-k, k + 1):
            x, y = i * step, j * step
            if math.hypot(x, y) > r_max:
                continue
            P = pcbnew.VECTOR2I(ox + MM(x), oy + MM(y))
            ring = [P] + [pcbnew.VECTOR2I(P.x + int(MM(margin) * math.cos(a * math.pi / 4)),
                                          P.y + int(MM(margin) * math.sin(a * math.pi / 4))) for a in range(8)]
            if not all(fills[l].Contains(pt) for l in fills for pt in ring):
                continue
            if any(z.Outline().Contains(P) for z in keepouts):
                continue
            if any((h[0] - P.x) ** 2 + (h[1] - P.y) ** 2 < h[2] ** 2 for h in holes):   # clear of vias and drilled pads
                continue
            add_via(board, gnd, P.x, P.y)
            n += 1
    print("stitching vias:", n)

def hand_routes(board):
    """Tracks Freerouting can't or won't lay, added after the import:
    - RF_ANT (it won't enter the antenna keepout): module pad 9 -> the antenna wire hole, 0.5 mm on the top.
    (The RP2040 TESTEN stub is a locked pre-route in gen_board.py.)"""
    def pad(ref, n):
        return next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == n).GetPosition()
    def track(pts, net, w):
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net)
            board.Add(t)
    off = lambda p, dx, dy: pcbnew.VECTOR2I(p.x + MM(dx), p.y + MM(dy))
    ant = board.FindNet("/RF_ANT")
    p9, wire = pad("U7", "9"), pad("TP17", "1")
    track([p9, off(p9, 3.5, 0.4), wire], ant, 0.5)

def local_fixes(board):
    """Spots in the kept session (puck-integrated-19.ses) that break the board rules, fixed after import:
    - SWDIO leaves RP2040 pad 25 necked to 0.12 mm, just off the pad's center line: re-laid on the center line at 0.2.
    - A VBOOST_IN via near JP1 sits 0.17 mm from a VBAT_SW track (0.25 needed): moved to the nearest spot that
      clears all other copper, with its two tracks re-joined."""
    import math
    def P(x, y): return pcbnew.VECTOR2I(MM(100 + x), MM(100 + y))
    def at(q, x, y): return abs(pcbnew.ToMM(q.x) - 100 - x) < 0.01 and abs(pcbnew.ToMM(q.y) - 100 - y) < 0.01
    tracks = [t for t in board.GetTracks()]
    for t in tracks:
        if t.GetNetname() == "/SWDIO" and t.GetClass() == "PCB_TRACK" and pcbnew.ToMM(t.GetWidth()) < 0.15:
            t.SetWidth(MM(0.2))
            for q, setter in ((t.GetStart(), t.SetStart), (t.GetEnd(), t.SetEnd)):
                if abs(pcbnew.ToMM(q.y) - 100 + 28.485) < 0.01 or abs(pcbnew.ToMM(q.y) - 100 + 28.382) < 0.01:
                    setter(pcbnew.VECTOR2I(q.x, MM(100 - 28.4)))
        if t.GetNetname() == "/SWDIO" and t.GetClass() == "PCB_TRACK" and at(t.GetEnd(), 2.202, -28.485) and at(t.GetStart(), 2.564, -28.485):
            t.SetStart(P(2.564, -28.4))
    via = next((t for t in tracks if t.GetClass() == "PCB_VIA" and t.GetNetname() == "/VBOOST_IN"
                and at(t.GetPosition(), -21.054, -29.486)), None)
    if via is None:
        print("local fixes: VBOOST_IN via not found (session changed?)"); return
    others = []                                   # (seg a, seg b, half width) of other-net copper, both layers
    for t in tracks:
        if t.GetNetname() == "/VBOOST_IN":
            continue
        if t.GetClass() == "PCB_VIA":
            others.append((t.GetPosition(), t.GetPosition(), t.GetWidth(pcbnew.F_Cu) / 2))
        else:
            others.append((t.GetStart(), t.GetEnd(), t.GetWidth() / 2))
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            if pd.GetNetname() != "/VBOOST_IN":
                bb = pd.GetBoundingBox()
                others.append((bb.GetCenter(), bb.GetCenter(), max(bb.GetWidth(), bb.GetHeight()) / 2))
    def dist(q, a, b):
        ax, ay, bx, by, px, py = a.x, a.y, b.x, b.y, q.x, q.y
        L = (bx - ax) ** 2 + (by - ay) ** 2
        u = 0 if L == 0 else max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L))
        return math.hypot(px - ax - u * (bx - ax), py - ay - u * (by - ay))
    need = MM(0.4 + 0.30)                         # via radius + clearance (with margin)
    best = None
    for r in [k * 0.05 for k in range(1, 31)]:
        for a in range(0, 360, 15):
            q = P(-21.054 + r * math.cos(math.radians(a)), -29.486 + r * math.sin(math.radians(a)))
            if all(dist(q, a_, b_) - hw >= need for a_, b_, hw in others):
                best = q; break
        if best:
            break
    old = via.GetPosition()
    for t in tracks:
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "/VBOOST_IN":
            if t.GetStart() == old: t.SetStart(best)
            if t.GetEnd() == old: t.SetEnd(best)
    via.SetPosition(best)
    print("local fixes: SWDIO stub re-laid; VBOOST_IN via moved %.2f mm" % pcbnew.ToMM(int(math.hypot(best.x - old.x, best.y - old.y))))

def fix_thin_vias(board, min_ring=0.1):
    """Freerouting sometimes lays a via at the board's minimum size (0.5 mm) with its net class's larger drill
    (0.4 mm), leaving a 0.05 mm ring. Give such vias their net class's diameter (drill + 0.4)."""
    n = 0
    for v in board.GetTracks():
        if v.GetClass() == "PCB_VIA" and (pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)) - pcbnew.ToMM(v.GetDrillValue())) / 2 < min_ring:
            d = max(0.6, pcbnew.ToMM(v.GetDrillValue()) + 0.4)   # the net classes: 0.3 drill / 0.6, 0.4 / 0.8
            v.SetWidth(MM(d)); n += 1
    print("thin vias widened:", n)

def drop_floating_vias(board):
    """Remove GND stitching vias that ended up connected on fewer than both layers after the final fill."""
    gnd = board.FindNet("GND").GetNetCode()
    fills = {}
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetCode() == gnd:
            for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                if z.IsOnLayer(layer):
                    fills[layer] = z.GetFilledPolysList(layer)
    ends = set()
    for t in board.GetTracks():
        if t.GetClass() != "PCB_VIA":
            ends.add((t.GetStart().x, t.GetStart().y)); ends.add((t.GetEnd().x, t.GetEnd().y))
    gone = [v for v in board.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetCode() == gnd and not v.IsLocked()
            and (v.GetPosition().x, v.GetPosition().y) not in ends
            and not all(fills[l].Contains(v.GetPosition()) for l in fills)]
    for v in gone:
        board.Remove(v)
    print("floating vias removed:", len(gone))

def ground_pieces(board):
    """GND pour islands (both layers) and how they join up through GND vias, plated holes, SMD pads and tracks.
    Returns (islands [(layer, poly, bbox)], pieces): pieces are lists of island indexes, largest last."""
    gnd = board.FindNet("GND").GetNetCode()
    isl = []
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetCode() != gnd:
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if z.IsOnLayer(layer):
                polys = z.GetFilledPolysList(layer)
                for i in range(polys.OutlineCount()):
                    sp = pcbnew.SHAPE_POLY_SET(); sp.AddOutline(polys.Outline(i))
                    for h in range(polys.HoleCount(i)):
                        sp.AddHole(polys.Hole(i, h))
                    isl.append((layer, sp, polys.Outline(i).BBox()))
    # nodes: islands first, then copper objects
    objs = []                                                   # (layers, [anchor points], item)
    for t in board.GetTracks():
        if t.GetNetCode() != gnd:
            continue
        if t.GetClass() == "PCB_VIA":
            objs.append(((pcbnew.F_Cu, pcbnew.B_Cu), [t.GetPosition()], t))
        else:
            objs.append(((t.GetLayer(),), [t.GetStart(), t.GetEnd()], t))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetCode() == gnd:
                layers = (pcbnew.F_Cu, pcbnew.B_Cu) if p.HasHole() else ((pcbnew.B_Cu,) if fp.IsFlipped() else (pcbnew.F_Cu,))
                objs.append((layers, [p.GetPosition()], p))
    n = len(isl)
    par = list(range(n + len(objs)))
    def root(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    def join(a, b):
        par[root(a)] = root(b)
    for k, (layers, pts, item) in enumerate(objs):
        for i, (l, sp, bb) in enumerate(isl):
            if l in layers and any(sp.Contains(q) for q in pts):
                join(n + k, i)
    pads = [(k, item) for k, (ly, pts, item) in enumerate(objs) if item.GetClass() == "PAD"]
    vias = {(item.GetPosition().x, item.GetPosition().y): k for k, (ly, pts, item) in enumerate(objs) if item.GetClass() == "PCB_VIA"}
    ends = {}
    for k, (layers, pts, item) in enumerate(objs):
        if item.GetClass() in ("PCB_TRACK", "PCB_ARC"):
            for q in pts:
                key = (q.x, q.y)
                if key in vias:
                    join(n + k, n + vias[key])
                if key in ends:
                    join(n + k, n + ends[key])
                ends[key] = k
                for kp, pad in pads:
                    if pad.HitTest(q):
                        join(n + k, n + kp)
    comps = {}
    for i in range(n):
        comps.setdefault(root(i), []).append(i)
    return isl, sorted(comps.values(), key=len)

def ground_repair(board, margin=0.5, step=0.1):
    """Join separate GND pieces to the main one: a via wherever an island of the piece overlaps a main-piece island on
    the other layer (both solid for `margin` around the spot, clear of holes and other vias). Fill again after."""
    import math
    gnd = board.FindNet("GND")
    isl, comps = ground_pieces(board)
    main = set(comps[-1])
    holes = [(t.GetPosition().x, t.GetPosition().y, MM(0.9)) for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    holes += [(p.GetPosition().x, p.GetPosition().y, p.GetDrillSize().x // 2 + MM(0.8))
              for fp in board.GetFootprints() for p in fp.Pads() if p.HasHole()]
    added = 0
    for piece in comps[:-1]:
        done = False
        for i in piece:
            if done:
                break
            layer, sp, bb = isl[i]
            others = [isl[j][1] for j in main if isl[j][0] != layer]
            x = bb.GetLeft()
            while x <= bb.GetRight() and not done:
                y = bb.GetTop()
                while y <= bb.GetBottom():
                    P = pcbnew.VECTOR2I(int(x), int(y))
                    ring = [P] + [pcbnew.VECTOR2I(P.x + int(MM(margin) * math.cos(a * math.pi / 4)),
                                                  P.y + int(MM(margin) * math.sin(a * math.pi / 4))) for a in range(8)]
                    if all(sp.Contains(q) for q in ring) and any(all(o.Contains(q) for q in ring) for o in others) \
                            and not any((h[0] - P.x) ** 2 + (h[1] - P.y) ** 2 < h[2] ** 2 for h in holes):
                        add_via(board, gnd, P.x, P.y, d=0.5, drill=0.3)
                        holes.append((P.x, P.y, MM(0.9)))
                        added += 1; done = True
                        break
                    y += MM(step)
                x += MM(step)
        if not done:
            print("  no spot to join the piece at", [(round(pcbnew.ToMM(isl[i][2].GetCenter().x) - 100, 1),
                                                      round(pcbnew.ToMM(isl[i][2].GetCenter().y) - 100, 1)) for i in piece])
    print("ground repair vias:", added)
    return added

def ground_check(board):
    """GND pour islands (both layers) joined through GND vias and plated GND holes: should be one piece. DRC alone can
    miss an island that is tied to a pad (e.g. the RP2040's exposed pad boxed in by bottom tracks)."""
    isl, comps = ground_pieces(board)
    print(f"ground pour: {len(isl)} islands in {len(comps)} connected piece(s)")
    for m in comps[:-1]:
        print("  separate piece:", [("F" if isl[i][0] == pcbnew.F_Cu else "B", round(pcbnew.ToMM(isl[i][2].GetCenter().x) - 100, 1),
                                    round(pcbnew.ToMM(isl[i][2].GetCenter().y) - 100, 1)) for i in m])
    return len(comps)

def main():
    cmd, path = sys.argv[1], os.path.abspath(sys.argv[2])
    board = pcbnew.LoadBoard(PCB)
    if cmd == "export":
        ok = pcbnew.ExportSpecctraDSN(board, path)
        print("DSN", "written" if ok else "FAILED", path)
    elif cmd == "import":
        ok = pcbnew.ImportSpecctraSES(board, path)
        if not ok:
            raise SystemExit("SES import failed")
        hand_routes(board)
        local_fixes(board)
        fix_thin_vias(board)
        # fill keeping islands, stitch them (pockets enclosed by tracks get a via), then fill again dropping
        # whatever is still floating
        pours = [z for z in board.Zones() if not z.GetIsRuleArea()]
        for z in pours:
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        stitch(board)
        for z in pours:
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        drop_floating_vias(board)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        for _ in range(3):                       # join separate ground pieces, refill, check again
            if ground_check(board) == 1 or not ground_repair(board):
                break
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(PCB)
        print("imported", path, "tracks:", len(board.GetTracks()))

if __name__ == "__main__":
    main()
