"""
ECO346 Assignment 4 (Fall 2026): foreign remittances across Pakistan's districts, PSLM 2019-20.
Registration number FA24-BED-080  ->  k = ((80-1) mod 126) + 1 = 80  (focus district).
Language: Python (pandas, numpy, matplotlib, sqlite3; no geopandas needed).

All three inputs are read straight from the course repository (downloaded in memory / to a temp file).
For offline testing only, set the environment variable DVTE_BASE to a folder holding the same files.
Run:  python code/a4_remittances.py      (writes SVGs to figures/ and numbers to output/results.json)
"""
import io, json, os, sqlite3, struct, tempfile, urllib.request
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import PathPatch, Patch
from matplotlib.path import Path

BASE = "https://raw.githubusercontent.com/rafi-amiruddin/DVTE/main/data/"
LOCAL = os.environ.get("DVTE_BASE")          # testing hook only
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "figures"); OUT = os.path.join(ROOT, "output")
os.makedirs(FIG, exist_ok=True); os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "eco346", "hatch.linewidth": 0.7,
                     "font.family": "DejaVu Sans"})
REG_NO = 80
SRC = "Source: PBS, PSLM 2019-20 household file (weights: hhweight)"
PROJ = "Projection: Albers equal-area conic (std. parallels 25N, 37N; centre 69E, 30N)"
RES = {}

# --------------------------------------------------------------------------- reading from the repo
def fetch(rel):
    if LOCAL:
        return open(os.path.join(LOCAL, os.path.basename(rel)), "rb").read()
    with urllib.request.urlopen(BASE + rel) as r:
        return r.read()

hh = pd.read_csv(io.BytesIO(fetch("pslm_hh_subset.csv")),
                 usecols=["hhid", "prov_code", "dist_code", "hhweight", "hh_inc_remit_for"])
codes = pd.read_csv(io.BytesIO(fetch("geo/pslm2019_district_codes.csv")))
tmp = tempfile.NamedTemporaryFile(suffix=".gpkg", delete=False); tmp.write(fetch("geo/pak_districts_pslm2019.gpkg")); tmp.close()
con = sqlite3.connect(tmp.name)
dist = pd.read_sql("select fid, geom, dist_code, district, province, pslm_prov, in_pslm, area_km2 from districts", con)
con.close(); os.unlink(tmp.name)

# --------------------------------------------------------------------------- geometry (GPKG blob -> WKB)
def wkb_rings(buf):
    """Return a list of polygons; each polygon is a list of rings (Nx2 arrays). Handles (Multi)Polygon."""
    pos = 0
    def rd(fmt, bo):
        nonlocal pos
        v = struct.unpack(bo + fmt, buf[pos:pos + struct.calcsize(fmt)]); pos += struct.calcsize(fmt); return v
    def geom():
        nonlocal pos
        bo = "<" if buf[pos] == 1 else ">"; pos += 1
        t = rd("I", bo)[0] % 1000
        if t == 3:
            polys = []; nr = rd("I", bo)[0]; rings = []
            for _ in range(nr):
                n = rd("I", bo)[0]
                rings.append(np.array(struct.unpack(bo + "d" * (2 * n), buf[pos:pos + 16 * n])).reshape(n, 2)); pos += 16 * n
            return [rings]
        if t == 6:
            n = rd("I", bo)[0]; out = []
            for _ in range(n): out += geom()
            return out
        raise ValueError("unsupported WKB type %d" % t)
    return geom()

def gpkg_to_polys(blob):
    flags = blob[3]; env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    return wkb_rings(blob[8 + env:])

def albers(lon, lat, p1=25., p2=37., lat0=30., lon0=69.):
    r = np.radians
    n = (np.sin(r(p1)) + np.sin(r(p2))) / 2; C = np.cos(r(p1)) ** 2 + 2 * n * np.sin(r(p1))
    rho = np.sqrt(C - 2 * n * np.sin(r(lat))) / n; rho0 = np.sqrt(C - 2 * n * np.sin(r(lat0))) / n
    th = n * r(lon - lon0)
    return rho * np.sin(th), rho0 - rho * np.cos(th)

def to_path(polys):
    verts, codes_ = [], []
    for rings in polys:
        for ring in rings:
            x, y = albers(ring[:, 0], ring[:, 1]); xy = np.column_stack([x, y])
            verts.append(xy); codes_ += [Path.MOVETO] + [Path.LINETO] * (len(xy) - 2) + [Path.CLOSEPOLY]
    return Path(np.vstack(verts), codes_)

dist["path"] = [to_path(gpkg_to_polys(b)) for b in dist.geom]
def centre(p):
    v = p.vertices; return (v[:, 0].min() + v[:, 0].max()) / 2, (v[:, 1].min() + v[:, 1].max()) / 2

# =========================================================================== Q1
# household "receives foreign remittances" if hh_inc_remit_for > 0; missing values left out of every share.
n_rows = hh.groupby("dist_code").size().rename("n_hh")                       # households in the file
v = hh.dropna(subset=["hh_inc_remit_for"]).copy()
v["recv"] = (v.hh_inc_remit_for > 0).astype(float)
v["w_recv"] = v.recv * v.hhweight
g = v.groupby("dist_code")
share = (g.w_recv.sum() / g.hhweight.sum() * 100).rename("share")           # percent of households
res = pd.concat([n_rows, share], axis=1).reset_index()
res = res.merge(codes[["dist_code", "pslm_name"]], on="dist_code", how="right")
assert len(res) == 126
m = dist.merge(res, on="dist_code", how="left")                              # join on dist_code (133 map units)
RES["Q1"] = {"map_units_total": int(len(m)), "map_units_with_value": int(m.share.notna().sum()),
             "districts_fewer_than_50_hh": int((res.n_hh < 50).sum()),
             "districts_share_exactly_zero": int((res.share == 0).sum()),
             "districts_missing_remit_values_dropped": int(hh.hh_inc_remit_for.isna().sum()),
             "fewer_than_50_list": res[res.n_hh < 50].merge(dist[["dist_code", "district"]], on="dist_code")[["district", "n_hh"]].values.tolist()}
x = res.share.values

# =========================================================================== Q2
def jenks_breaks(data, k):
    """Exact Fisher-Jenks (minimum within-class sum of squares). Returns class upper bounds."""
    d = np.sort(np.asarray(data, float)); n = len(d)
    cs = np.r_[0, np.cumsum(d)]; cs2 = np.r_[0, np.cumsum(d * d)]
    sse = lambda i, j: cs2[j] - cs2[i] - (cs[j] - cs[i]) ** 2 / (j - i)
    D = np.full((k + 1, n + 1), np.inf); B = np.zeros((k + 1, n + 1), int); D[0, 0] = 0
    for c in range(1, k + 1):
        for j in range(c, n + 1):
            for i in range(c - 1, j):
                val = D[c - 1, i] + sse(i, j)
                if val < D[c, j]: D[c, j], B[c, j] = val, i
    out, j = [], n
    for c in range(k, 0, -1): out.append(d[j - 1]); j = B[c, j]
    return np.array(out[::-1])

def classify(vals, upper):                       # class 0..k-1, class i = (upper[i-1], upper[i]]
    return np.searchsorted(upper, vals, side="left")

# 2.1 five-class quantile breaks
qb = np.quantile(x, [0, .2, .4, .6, .8, 1])
q_cls = classify(x, qb[1:])
try:
    pd.qcut(x, 5); qerr = None
except ValueError as e:
    qerr = str(e)
RES["Q2"] = {"quantile_edges": np.round(qb, 3).tolist(), "quantile_class_counts": np.bincount(q_cls, minlength=5).tolist(),
             "pandas_qcut_error": qerr, "n_zero": int((x == 0).sum()), "share_zero_pct_of_districts": round((x == 0).mean() * 100, 1)}

# 2.2 own classification (zero as its own class) and Fisher-Jenks
own_up = np.array([0, 2, 5, 10, x.max()])                    # (0], (0,2], (2,5], (5,10], (10,max]
own_cls = classify(x, own_up)
fj_up = jenks_breaks(x, 5); fj_cls = classify(x, fj_up)
RES["Q2"].update({"own_upper_bounds": np.round(own_up, 3).tolist(), "own_class_counts": np.bincount(own_cls, minlength=5).tolist(),
                  "jenks_upper_bounds": np.round(fj_up, 3).tolist(), "jenks_class_counts": np.bincount(fj_cls, minlength=5).tolist(),
                  "jenks_min": round(float(x.min()), 3)})
res["own_class"] = own_cls + 1; res["jenks_class"] = fj_cls + 1
m = dist.merge(res, on="dist_code", how="left")

PAL = ["#f2f0e6", "#c7e6c0", "#74c1b3", "#2c8fb0", "#16407a"]      # same 5-step palette on every map (1 = lowest)
GRAY = "#bdbdbd"

def lab(up, first_zero):
    lo = [0] + list(up[:-1]); out = []
    for i, (a, b) in enumerate(zip(lo, up)):
        if first_zero and i == 0: out.append("exactly 0")
        elif i == 0: out.append(f"{x.min():.1f} to {b:.1f}")
        else: out.append(f"{a:.1f} to {b:.1f}" if i < 4 else f"{a:.1f} to {b:.1f}")
    return out

def draw(ax, classes, fills=None, hatch=True, label_unsurveyed=True, edge="white"):
    fc, patches, hp = [], [], []
    for i, r in m.iterrows():
        p = PathPatch(r.path); patches.append(p)
        if fills is not None: fc.append(fills[i])
        else: fc.append(GRAY if np.isnan(r.share) else PAL[int(classes[i]) - 1])
        if hatch and r.in_pslm == 1 and r.n_hh < 50: hp.append(PathPatch(r.path))
    ax.add_collection(PatchCollection(patches, facecolors=fc, edgecolors=edge, linewidths=0.3))
    if hp: ax.add_collection(PatchCollection(hp, facecolors="none", edgecolors="black", hatch="/////", linewidths=0))
    if label_unsurveyed:
        for i, r in m.iterrows():
            if r.in_pslm != 1:
                cx, cy = centre(r.path); nm = {"Azad Jammu and Kashmir": "AJK"}.get(r.district, r.district)
                ax.text(cx, cy, f"{nm}\nnot surveyed", fontsize=4.2, ha="center", va="center", color="#333", linespacing=1.0)
    allv = np.vstack([p.vertices for p in m.path]); ax.set_xlim(allv[:, 0].min() - .01, allv[:, 0].max() + .01)
    ax.set_ylim(allv[:, 1].min() - .01, allv[:, 1].max() + .01); ax.set_aspect("equal"); ax.axis("off")

def legend_items(labels, counts, first_zero):
    h = [Patch(facecolor=PAL[i], edgecolor="#555", linewidth=.4, label=f"{labels[i]}  (n = {counts[i]})") for i in range(5)]
    h += [Patch(facecolor=GRAY, edgecolor="#555", linewidth=.4, label="Not surveyed (7 map units, gray)"),
          Patch(facecolor="white", edgecolor="black", hatch="/////", linewidth=.4, label="Fewer than 50 households in file")]
    return h

fig, axs = plt.subplots(1, 2, figsize=(14, 8.6))
own_lab = ["exactly 0", "0 to 2", "2 to 5", "5 to 10", f"10 to {x.max():.1f}"]
fj_lab = [f"{x.min():.1f} to {fj_up[0]:.1f}"] + [f"{fj_up[i-1]:.1f} to {fj_up[i]:.1f}" for i in range(1, 5)]
draw(axs[0], own_cls + 1); draw(axs[1], fj_cls + 1)
axs[0].set_title("A. Own classification: zero as its own class, then round breaks", fontsize=10, loc="left")
axs[1].set_title("B. Fisher-Jenks, 5 classes (minimum within-class variance)", fontsize=10, loc="left")
axs[0].legend(handles=legend_items(own_lab, np.bincount(own_cls, minlength=5), True), title="% of households receiving\nforeign remittances (districts)",
              loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=7.5, title_fontsize=8, frameon=False)
axs[1].legend(handles=legend_items(fj_lab, np.bincount(fj_cls, minlength=5), False), title="% of households receiving\nforeign remittances (districts)",
              loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=7.5, title_fontsize=8, frameon=False)
fig.suptitle("Households receiving foreign remittances by district, Pakistan, 2019-20 (% of households, survey-weighted)", fontsize=12, x=0.01, ha="left", y=0.97)
fig.text(0.01, 0.015, SRC + ". " + PROJ + ". Gray = not surveyed (Gilgit-Baltistan, Azad Jammu and Kashmir, five Balochistan districts).", fontsize=7.5)
fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.2, wspace=0.02)
fig.savefig(os.path.join(FIG, "q2_district_maps.svg")); plt.close(fig)

# =========================================================================== Q3
pmap = {1: "Khyber Pakhtunkhwa", 2: "Punjab (incl. Islamabad)", 3: "Sindh", 4: "Balochistan"}
v2 = v.merge(dist[["dist_code", "pslm_prov"]], on="dist_code", how="left")          # Islamabad (212) -> pslm_prov 2
assert v2.pslm_prov.notna().all()
gp = v2.groupby("pslm_prov"); pshare = gp.w_recv.sum() / gp.hhweight.sum() * 100
RES["Q3"] = {"province_shares": {pmap[int(k)]: round(float(val), 1) for k, val in pshare.items()},
             "province_shares_unrounded": {pmap[int(k)]: float(val) for k, val in pshare.items()}}
# which districts are most misrepresented by their province average?
mm = m[m.in_pslm == 1].copy(); mm["prov_share"] = mm.pslm_prov.map(pshare); mm["gap"] = mm.share - mm.prov_share
RES["Q3"]["largest_gaps"] = mm.reindex(mm.gap.abs().sort_values(ascending=False).index)[["district", "province", "share", "prov_share", "gap", "n_hh"]].head(8).round(2).values.tolist()
RES["Q3"]["districts_per_province_range"] = {pmap[int(p)]: [round(float(d.share.min()), 1), round(float(d.share.max()), 1), int((d.share == 0).sum()), int(len(d))]
                                             for p, d in mm.groupby("pslm_prov")}
m["prov_share"] = m.pslm_prov.map(pshare)
prov_cls = np.array([np.nan if np.isnan(s) else classify([s], own_up)[0] + 1 for s in m.prov_share])
fig, axs = plt.subplots(1, 2, figsize=(14, 8.6))
draw(axs[0], prov_cls, edge="none", hatch=False)
for i, r in m.iterrows():                          # province labels (centre of each province's districts)
    pass
for p, d in m[m.in_pslm == 1].groupby("pslm_prov"):
    pts = np.vstack([q.vertices for q in d.path]); cx, cy = np.median(pts[:, 0]), np.median(pts[:, 1])
    axs[0].text(cx, cy, f"{ {1:'KP',2:'Punjab',3:'Sindh',4:'Balochistan'}[int(p)] }\n{pshare[p]:.1f}%", ha="center", va="center", fontsize=8, fontweight="bold",
                color="white" if PAL[int(classify([pshare[p]], own_up)[0])] in PAL[3:] else "black")
draw(axs[1], own_cls + 1)
axs[0].set_title("A. Province shares (weighted, from the household file)", fontsize=10, loc="left")
axs[1].set_title("B. District shares (same classes and colours)", fontsize=10, loc="left")
axs[1].legend(handles=legend_items(own_lab, np.bincount(own_cls, minlength=5), True), title="% of households receiving\nforeign remittances",
              loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=7.5, title_fontsize=8, frameon=False)
fig.suptitle("Foreign remittances: province against district, Pakistan, 2019-20 (% of households receiving, survey-weighted)", fontsize=12, x=0.01, ha="left", y=0.97)
fig.text(0.01, 0.015, SRC + ". " + PROJ + ". One common colour scale on both maps; gray = not surveyed.", fontsize=7.5)
fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.2, wspace=0.02)
fig.savefig(os.path.join(FIG, "q3_province_vs_district.svg")); plt.close(fig)

# =========================================================================== Q4  (focus district)
k = ((REG_NO - 1) % 126) + 1
fc_code = int(codes.dist_code.iloc[k - 1]); fr = res[res.dist_code == fc_code].iloc[0]
fname = dist.loc[dist.dist_code == fc_code, "district"].iloc[0]
RES["Q4"] = {"k": k, "dist_code": fc_code, "pslm_name": fr.pslm_name, "map_name": fname, "share_pct": float(fr.share),
             "n_households": int(fr.n_hh), "jenks_class": int(fr.jenks_class), "own_class": int(fr.own_class),
             "n_receiving_in_file": int(((hh.dist_code == fc_code) & (hh.hh_inc_remit_for > 0)).sum()),
             "n_psu": int(pd.read_csv(io.BytesIO(fetch("pslm_hh_subset.csv")), usecols=["dist_code", "psu"]).query("dist_code==@fc_code").psu.nunique()),
             "rule_of_three_upper_95_pct": round(300 / fr.n_hh, 2)}

# =========================================================================== Q5  redesign: shares with uncertainty
def wilson(p, neff, z=1.96):
    den = 1 + z * z / neff; c = (p + z * z / (2 * neff)) / den
    h = z * np.sqrt(p * (1 - p) / neff + z * z / (4 * neff * neff)) / den
    return max(c - h, 0), min(c + h, 1)
gw = v.groupby("dist_code")
neff = (gw.hhweight.sum() ** 2 / gw.apply(lambda d: (d.hhweight ** 2).sum(), include_groups=False)).rename("neff")
r5 = res.merge(neff.reset_index(), on="dist_code").merge(dist[["dist_code", "district", "pslm_prov"]], on="dist_code")
ci = np.array([wilson(s / 100, ne) for s, ne in zip(r5.share, r5.neff)]) * 100
r5["lo"], r5["hi"] = ci[:, 0], ci[:, 1]
RES["Q5"] = {"n_ci_includes_zero_or_lt1": int((r5.lo < 1).sum()), "median_ci_width_pp": round(float((r5.hi - r5.lo).median()), 1),
             "widest_ci": r5.assign(w=r5.hi - r5.lo).sort_values("w", ascending=False)[["district", "n_hh", "share", "lo", "hi"]].head(5).round(1).values.tolist(),
             "n_zero_with_upper_above_5": int(((r5.share == 0) & (r5.hi > 5)).sum()),
             "n_lt50_upper_widths": [round(float(w), 1) for w in (r5[r5.n_hh < 50].hi - r5[r5.n_hh < 50].lo)]}
fig, axs = plt.subplots(1, 4, figsize=(15, 10.5), sharex=True)
for ax, p in zip(axs, [1, 2, 3, 4]):
    d = r5[r5.pslm_prov == p].sort_values("share").reset_index(drop=True)
    y = np.arange(len(d)); small = d.n_hh < 50
    ax.hlines(y, d.lo, d.hi, color=np.where(small, "#c0392b", "#2c8fb0"), lw=1.4)
    ax.scatter(d.share, y, s=11, color=np.where(small, "#c0392b", "#16407a"), zorder=3)
    ax.set_yticks(y); ax.set_yticklabels([f"{n} ({int(c)})" for n, c in zip(d.district, d.n_hh)], fontsize=6.3)
    ax.set_title(pmap[p].replace(" (incl. Islamabad)", "") + f"  (province: {pshare[p]:.1f}%)", fontsize=9, loc="left")
    ax.axvline(pshare[p], color="#888", lw=0.8, ls="--"); ax.grid(axis="x", color="#e5e5e5", lw=.5); ax.set_axisbelow(True)
    ax.set_ylim(-1, len(d)); ax.spines[["top", "right"]].set_visible(False); ax.set_xlabel("% of households receiving remittances", fontsize=7.5)
axs[0].set_xlim(-0.5, 62)
fig.suptitle("District remittance shares with 95% intervals, Pakistan, 2019-20 (% of households; districts sorted within province)", fontsize=12, x=0.01, ha="left", y=0.985)
fig.text(0.01, 0.006, SRC + ". Dot = weighted share; bar = 95% Wilson interval using Kish effective sample size (ignores PSU clustering,\n"
         "so true intervals are wider). Label: district (households in file). Red = fewer than 50 households. Dashed line = province share. 7 unsurveyed map units not shown.", fontsize=7)
fig.subplots_adjust(left=0.085, right=0.995, top=0.945, bottom=0.075, wspace=0.62)
fig.savefig(os.path.join(FIG, "q5_redesign_intervals.svg")); plt.close(fig)

res.to_csv(os.path.join(OUT, "district_results.csv"), index=False)
json.dump(RES, open(os.path.join(OUT, "results.json"), "w"), indent=1, default=str)
print(json.dumps(RES, indent=1, default=str))
