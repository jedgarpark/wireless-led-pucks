#!/usr/bin/env python3
"""Autoroute the carrier with Freerouting: export Specctra DSN, run the router, import the SES.

Run with KiCad's bundled Python (pcbnew), e.g. ./kpy route.py ...:
  route.py export <dsn>          write the DSN (net classes from the .kicad_pro)
  route.py import <ses>          load the routed session into puck-carrier.kicad_pcb, refill zones, save
Freerouting (CLI build, v2.6.0) runs between the two:  freerouting-cli -de <dsn> -do <ses> -mp 20

The routed session is kept as puck-carrier.ses, so the board rebuilds without the router:
  gen_board.py && route.py import puck-carrier.ses
(re-route whenever placement changes). Import also adds GND stitching vias and refills the pours.
"""
import os, sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "puck-carrier.kicad_pcb")

MM = pcbnew.FromMM

def add_via(board, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(drill)); v.SetNet(net)
    board.Add(v)
    return v

def stitch(board, step=4.0, r_max=41.0, margin=0.9):
    """GND stitching vias on a grid wherever both GND pours are solid around the spot (and vias are allowed)."""
    import math
    gnd = board.FindNet("/GND")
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
        board.Save(PCB)
        print("imported", path, "tracks:", len(board.GetTracks()))

if __name__ == "__main__":
    main()
