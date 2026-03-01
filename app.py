"""
Base Plate Topology Optimizer — Streamlit Web App
Optimizes material layout for steel column base plates using SIMP method.
"""

import streamlit as st
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.ndimage import gaussian_filter
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import colors
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch
import matplotlib.patheffects as pe
from skimage import measure
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import ezdxf
import io
import time

# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Base Plate Topology Optimizer",
    page_icon="🔩",
    layout="wide",
)

# ============================================================
# CUSTOM CSS
# ============================================================

st.markdown("""
<style>
    /* Overall theme */
    .main .block-container { padding-top: 1.5rem; max-width: 1200px; }
    
    /* Header */
    .hero-header {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
        color: white;
        padding: 2rem 2.5rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 20px rgba(0,0,0,0.15);
    }
    .hero-header h1 { margin: 0 0 0.3rem 0; font-size: 1.9rem; }
    .hero-header p { margin: 0; opacity: 0.85; font-size: 0.95rem; }
    
    /* Cards */
    .param-card {
        background: #f8f9fa;
        border: 1px solid #e0e0e0;
        border-radius: 10px;
        padding: 1.2rem 1.5rem;
        margin-bottom: 1rem;
    }
    .param-card h3 { margin: 0 0 0.8rem 0; color: #1a1a2e; font-size: 1.05rem; }
    
    /* Status badges */
    .status-running { 
        background: #fff3cd; border: 1px solid #ffc107;
        padding: 0.5rem 1rem; border-radius: 8px; 
        color: #856404; font-weight: 500;
    }
    .status-done { 
        background: #d4edda; border: 1px solid #28a745;
        padding: 0.5rem 1rem; border-radius: 8px; 
        color: #155724; font-weight: 500;
    }
    
    /* Iteration log */
    .iter-log {
        font-family: 'SF Mono', 'Fira Code', monospace;
        font-size: 0.78rem;
        background: #1a1a2e;
        color: #00ff88;
        padding: 1rem;
        border-radius: 8px;
        max-height: 300px;
        overflow-y: auto;
    }
    
    /* Metrics row */
    .metric-box {
        background: white;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 0.8rem 1rem;
        text-align: center;
    }
    .metric-box .value { font-size: 1.5rem; font-weight: 700; color: #0f3460; }
    .metric-box .label { font-size: 0.75rem; color: #666; text-transform: uppercase; }

    /* Info cards */
    .info-card {
        background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
        border: 1px solid #dee2e6;
        border-radius: 10px;
        padding: 1.2rem 1.5rem;
        margin-bottom: 0.8rem;
    }
    .info-card h4 { margin: 0 0 0.5rem 0; color: #1a1a2e; }
    .info-card p { margin: 0; color: #495057; font-size: 0.9rem; line-height: 1.5; }

    /* Step badges */
    .step-badge {
        display: inline-block;
        background: #0f3460;
        color: white;
        width: 28px; height: 28px;
        border-radius: 50%;
        text-align: center;
        line-height: 28px;
        font-weight: 700;
        font-size: 0.85rem;
        margin-right: 8px;
    }
    .step-row {
        display: flex;
        align-items: center;
        margin-bottom: 0.6rem;
        font-size: 0.92rem;
        color: #333;
    }

    /* Use case pills */
    .use-case-pill {
        display: inline-block;
        background: #e3f2fd;
        border: 1px solid #90caf9;
        color: #1565c0;
        padding: 0.3rem 0.8rem;
        border-radius: 20px;
        font-size: 0.8rem;
        margin: 0.2rem;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================
# HEADER
# ============================================================

st.markdown("""
<div class="hero-header">
    <h1>🔩 Base Plate Topology Optimizer</h1>
    <p style="font-size: 1.05rem; opacity: 0.95; margin-bottom: 0.5rem;">
        Design lighter, stronger steel base plates using topology optimization.
    </p>
    <p style="font-size: 0.88rem; opacity: 0.75;">
        This tool removes unnecessary material from a steel column base plate while keeping it strong enough
        to transfer loads from the column to the concrete foundation through the anchor bolts.
        No engineering experience required — just set your dimensions, hit optimize, and download the result.
    </p>
</div>
""", unsafe_allow_html=True)

# ============================================================
# ILLUSTRATED BASE PLATE DIAGRAM
# ============================================================

def draw_baseplate_illustration():
    """Draw an annotated illustration showing what a base plate is and its components."""
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.set_xlim(-5, 55)
    ax.set_ylim(-5, 60)
    ax.set_aspect('equal')
    ax.axis('off')
    fig.patch.set_facecolor('#f8f9fa')
    ax.set_facecolor('#f8f9fa')

    # --- Concrete foundation (bottom block) ---
    foundation = Rectangle((-3, -3), 56, 10, linewidth=1.5,
                           edgecolor='#6d6875', facecolor='#d5d0cd', zorder=1)
    ax.add_patch(foundation)
    # Hatch pattern for concrete
    for i in range(0, 56, 4):
        ax.plot([i - 3, i - 1], [-3, 5], color='#a8a3a0', linewidth=0.5, zorder=1)
    ax.text(25, 1.5, 'CONCRETE FOUNDATION', ha='center', va='center',
            fontsize=7, color='#4a4545', fontweight='bold', zorder=2)

    # --- Base plate (flat rectangle) ---
    plate = Rectangle((2, 7), 46, 5, linewidth=2,
                       edgecolor='#333', facecolor='#b0bec5', zorder=3)
    ax.add_patch(plate)
    ax.text(25, 9.5, 'STEEL BASE PLATE', ha='center', va='center',
            fontsize=7.5, color='#1a1a2e', fontweight='bold', zorder=4)

    # --- Anchor bolts (4 corner pattern) ---
    bolt_positions = [(7, 7), (43, 7), (7, 12), (43, 12)]
    for bx, by in bolt_positions:
        # Bolt shaft going through plate into foundation
        ax.plot([bx, bx], [-1, by + 3], color='#c62828', linewidth=2.5, zorder=5)
        # Nut on top
        nut = Rectangle((bx - 1.5, by + 2.5), 3, 2, linewidth=1,
                         edgecolor='#b71c1c', facecolor='#ef5350', zorder=6)
        ax.add_patch(nut)
        # Washer
        ax.plot([bx - 2, bx + 2], [by + 2.5, by + 2.5], color='#c62828', linewidth=2, zorder=5)

    # --- Steel column (on top of plate) ---
    column = Rectangle((15, 12), 20, 32, linewidth=2,
                        edgecolor='#0d47a1', facecolor='#90caf9', zorder=3, alpha=0.85)
    ax.add_patch(column)
    ax.text(25, 28, 'STEEL\nCOLUMN', ha='center', va='center',
            fontsize=10, color='#0d47a1', fontweight='bold', zorder=4)

    # --- Load arrow ---
    ax.annotate('', xy=(25, 44), xytext=(25, 55),
                arrowprops=dict(arrowstyle='->', color='#e65100', lw=3))
    ax.text(25, 57, 'LOAD (kN)', ha='center', va='center',
            fontsize=9, color='#e65100', fontweight='bold')

    # --- Annotation arrows ---
    # Plate annotation
    ax.annotate('Base Plate\n(what you\'re optimizing!)',
                xy=(48, 9.5), xytext=(52, 20),
                fontsize=7.5, color='#1a1a2e', fontweight='bold',
                ha='left', va='center',
                arrowprops=dict(arrowstyle='->', color='#333', lw=1.2),
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#fff9c4', edgecolor='#f9a825'))

    # Bolt annotation
    ax.annotate('Anchor Bolts\n(hold plate down)',
                xy=(43, 5), xytext=(50, -2),
                fontsize=7, color='#c62828', fontweight='bold',
                ha='left', va='center',
                arrowprops=dict(arrowstyle='->', color='#c62828', lw=1.2),
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#ffebee', edgecolor='#ef9a9a'))

    # Column annotation
    ax.annotate('Column pushes\nload down',
                xy=(15, 25), xytext=(-4, 30),
                fontsize=7, color='#0d47a1', fontweight='bold',
                ha='right', va='center',
                arrowprops=dict(arrowstyle='->', color='#0d47a1', lw=1.2),
                bbox=dict(boxstyle='round,pad=0.3', facecolor='#e3f2fd', edgecolor='#90caf9'))

    fig.tight_layout()
    return fig


# ============================================================
# HELPER FUNCTIONS (same as CLI version)
# ============================================================

def get_bolt_pattern(pattern_name, plate_width, plate_height, edge_distance=None):
    if edge_distance is None:
        edge_distance = 0.15 * min(plate_width, plate_height)
    ex, ey = edge_distance, edge_distance
    w, h = plate_width, plate_height
    patterns = {
        '4-corner': [(ex, ey), (w - ex, ey), (ex, h - ey), (w - ex, h - ey)],
        '4-wide': [(ex, h/2 - ey), (ex, h/2 + ey), (w - ex, h/2 - ey), (w - ex, h/2 + ey)],
        '6-bolt': [(ex, ey), (w/2, ey), (w - ex, ey), (ex, h - ey), (w/2, h - ey), (w - ex, h - ey)],
        '8-bolt': [(ex, ey), (w/2, ey), (w - ex, ey), (ex, h/2), (w - ex, h/2),
                   (ex, h - ey), (w/2, h - ey), (w - ex, h - ey)],
    }
    return patterns.get(pattern_name, [])


def get_column_footprint(col_type, col_size, plate_width, plate_height):
    cx, cy = plate_width / 2, plate_height / 2
    if col_type == 'Square':
        half = col_size / 2
        return (cx - half, cy - half, cx + half, cy + half)
    elif col_type == 'Rectangular':
        hw, hh = col_size[0] / 2, col_size[1] / 2
        return (cx - hw, cy - hh, cx + hw, cy + hh)
    elif col_type == 'Circular':
        r = col_size / 2
        return (cx - r, cy - r, cx + r, cy + r)
    else:
        half = col_size / 2
        return (cx - half, cy - half, cx + half, cy + half)


def lk():
    E, nu = 1, 0.3
    k = np.array([1/2-nu/6, 1/8+nu/8, -1/4-nu/12, -1/8+3*nu/8,
                  -1/4+nu/12, -1/8-nu/8, nu/6, 1/8-3*nu/8])
    KE = E/(1-nu**2)*np.array([
        [k[0],k[1],k[2],k[3],k[4],k[5],k[6],k[7]],
        [k[1],k[0],k[7],k[6],k[5],k[4],k[3],k[2]],
        [k[2],k[7],k[0],k[5],k[6],k[3],k[4],k[1]],
        [k[3],k[6],k[5],k[0],k[7],k[2],k[1],k[4]],
        [k[4],k[5],k[6],k[7],k[0],k[1],k[2],k[3]],
        [k[5],k[4],k[3],k[2],k[1],k[0],k[7],k[6]],
        [k[6],k[3],k[4],k[1],k[2],k[7],k[0],k[5]],
        [k[7],k[2],k[1],k[4],k[3],k[6],k[5],k[0]]])
    return KE


def oc(nelx, nely, x, volfrac, dc, dv, g, passive_solid=None):
    l1, l2, move = 0, 1e9, 0.2
    n = nelx * nely
    xnew = np.zeros(n)
    free_mask = ~passive_solid if passive_solid is not None else np.ones(n, dtype=bool)
    n_passive = np.sum(~free_mask)
    vol_target = volfrac * n
    vol_free_target = vol_target - n_passive
    n_free = np.sum(free_mask)
    if vol_free_target <= 0:
        xnew[:] = x.copy()
        xnew[free_mask] = 0.001
        return xnew, 0
    while (l2 - l1) / (l1 + l2) > 1e-3:
        lmid = 0.5 * (l2 + l1)
        xnew[:] = np.maximum(0.001, np.maximum(x - move,
                    np.minimum(1.0, np.minimum(x + move,
                    x * np.sqrt(-dc / dv / lmid)))))
        gt = g + np.sum(dv[free_mask] * (xnew[free_mask] - x[free_mask]))
        if gt > 0:
            l1 = lmid
        else:
            l2 = lmid
    return xnew, gt


# ============================================================
# EXPORT HELPERS
# ============================================================

def generate_export_geometry(xPhys, nelx, nely, threshold=0.5, smooth_sigma=0.8,
                             simplify_tol=0.3, min_area=5.0, scale=1.0, flip_y=True):
    """Common contour extraction for DXF/SVG export. Returns a shapely geometry."""
    density = xPhys.reshape((nelx, nely)).T
    density_smooth = gaussian_filter(density, sigma=smooth_sigma)
    padded = np.pad(density_smooth, pad_width=1, mode='constant', constant_values=0)
    contours = measure.find_contours(padded, level=threshold)

    cleaned = []
    for contour in contours:
        if flip_y:
            coords = np.column_stack([(contour[:,1]-1)*scale, (nely-(contour[:,0]-1))*scale])
        else:
            coords = np.column_stack([(contour[:,1]-1)*scale, (contour[:,0]-1)*scale])
        cleaned.append(coords)

    polygons = []
    for coords in cleaned:
        if len(coords) >= 4:
            try:
                poly = Polygon(coords)
                if poly.is_valid and poly.area > 0:
                    polygons.append(poly)
            except Exception:
                continue
    if not polygons:
        return None

    polygons.sort(key=lambda p: p.area, reverse=True)
    solid_regions, hole_regions = [], []
    for poly in polygons:
        centroid = poly.representative_point()
        is_hole = any(larger.contains(centroid) for larger in solid_regions)
        (hole_regions if is_hole else solid_regions).append(poly)

    combined = unary_union(solid_regions) if solid_regions else polygons[0]
    if hole_regions:
        result = combined.difference(unary_union(hole_regions))
    else:
        result = combined
    result = result.buffer(0).simplify(simplify_tol, preserve_topology=True)
    if isinstance(result, MultiPolygon):
        c2 = [p for p in result.geoms if p.area >= min_area]
        if c2:
            result = MultiPolygon(c2) if len(c2) > 1 else c2[0]
    return result


def export_dxf_bytes(xPhys, nelx, nely, scale=1.0, bolt_positions=None, bolt_hole_diameter_mm=22.0):
    result = generate_export_geometry(xPhys, nelx, nely, scale=scale, flip_y=True)
    if result is None:
        return None
    doc = ezdxf.new(dxfversion='R2010')
    msp = doc.modelspace()
    def add_poly(polygon, ms):
        ext = list(polygon.exterior.coords)
        if len(ext) >= 3:
            ms.add_lwpolyline([(x,y) for x,y in ext], close=True,
                              dxfattribs={'layer': 'BASEPLATE_OUTLINE'})
        for interior in polygon.interiors:
            hc = list(interior.coords)
            if len(hc) >= 3:
                ms.add_lwpolyline([(x,y) for x,y in hc], close=True,
                                  dxfattribs={'layer': 'BASEPLATE_HOLES'})
    if isinstance(result, MultiPolygon):
        for poly in result.geoms:
            add_poly(poly, msp)
    elif isinstance(result, Polygon):
        add_poly(result, msp)
    # Add bolt hole circles
    if bolt_positions:
        plate_height = nely * scale
        bolt_radius = bolt_hole_diameter_mm / 2.0
        for bx, by in bolt_positions:
            cx, cy = bx, plate_height - by
            msp.add_circle((cx, cy), bolt_radius,
                           dxfattribs={'layer': 'BOLT_HOLES'})
    buf = io.StringIO()
    doc.write(buf)
    buf.seek(0)
    return buf.getvalue().encode('utf-8')


def export_svg_string(xPhys, nelx, nely, scale=1.0, bolt_positions=None, bolt_hole_diameter_mm=22.0):
    result = generate_export_geometry(xPhys, nelx, nely, scale=scale, flip_y=False)
    if result is None:
        return None
    minx, miny, maxx, maxy = result.bounds
    width, height = maxx - minx, maxy - miny
    margin = 1.0
    def poly_to_path(polygon):
        parts = []
        coords = list(polygon.exterior.coords)
        parts.append("M " + " L ".join(f"{x:.2f},{y:.2f}" for x,y in coords) + " Z")
        for interior in polygon.interiors:
            coords = list(interior.coords)
            parts.append("M " + " L ".join(f"{x:.2f},{y:.2f}" for x,y in coords) + " Z")
        return " ".join(parts)
    paths = []
    if isinstance(result, MultiPolygon):
        for poly in result.geoms:
            paths.append(poly_to_path(poly))
    elif isinstance(result, Polygon):
        paths.append(poly_to_path(result))
    # Build bolt hole circles
    bolt_circles = ""
    if bolt_positions:
        bolt_radius = bolt_hole_diameter_mm / 2.0
        circles = []
        for bx, by in bolt_positions:
            circles.append(f'  <circle cx="{bx:.2f}" cy="{by:.2f}" r="{bolt_radius:.2f}" fill="white" stroke="black" stroke-width="0.5"/>')
        bolt_circles = "\n" + "\n".join(circles)
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     width="{width+2*margin:.2f}mm" height="{height+2*margin:.2f}mm"
     viewBox="{minx-margin:.2f} {miny-margin:.2f} {width+2*margin:.2f} {height+2*margin:.2f}">
  <path d="{' '.join(paths)}" fill="black" fill-rule="evenodd" stroke="none"/>{bolt_circles}
</svg>'''
    return svg


# ============================================================
# SETUP PREVIEW FIGURE
# ============================================================

def draw_setup_preview(plate_w, plate_h, bolts, col_fp, col_type):
    fig, ax = plt.subplots(1, 1, figsize=(5, 5 * plate_h / plate_w))
    ax.set_xlim(-10, plate_w + 10)
    ax.set_ylim(-10, plate_h + 10)
    ax.set_aspect('equal')
    ax.set_facecolor('#f0f0f0')

    # Plate outline
    plate_rect = Rectangle((0, 0), plate_w, plate_h, linewidth=2,
                            edgecolor='#333', facecolor='#e8e8e8')
    ax.add_patch(plate_rect)

    # Column footprint
    cx1, cy1, cx2, cy2 = col_fp
    if col_type == 'Circular':
        r = (cx2 - cx1) / 2
        circle = Circle((plate_w/2, plate_h/2), r, linewidth=2,
                         edgecolor='#0066cc', facecolor='#cce0ff', alpha=0.6)
        ax.add_patch(circle)
    else:
        col_rect = Rectangle((cx1, cy1), cx2-cx1, cy2-cy1, linewidth=2,
                              edgecolor='#0066cc', facecolor='#cce0ff', alpha=0.6, linestyle='--')
        ax.add_patch(col_rect)

    # Bolts
    for bx, by in bolts:
        ax.plot(bx, by, 'o', markersize=10, markeredgecolor='#cc0000',
                markerfacecolor='#ff4444', markeredgewidth=2, zorder=5)

    # Labels
    ax.set_title(f"Plate: {plate_w} × {plate_h} mm", fontsize=11, fontweight='bold')
    ax.set_xlabel("Width (mm)")
    ax.set_ylabel("Height (mm)")

    # Legend
    ax.plot([], [], 'o', color='#ff4444', markersize=8, markeredgecolor='#cc0000',
            markeredgewidth=1.5, label=f'Bolts ({len(bolts)})')
    ax.plot([], [], 's', color='#cce0ff', markersize=10, markeredgecolor='#0066cc',
            markeredgewidth=1.5, label=f'Column ({col_type})')
    ax.legend(loc='upper right', fontsize=8)
    fig.tight_layout()
    return fig


# ============================================================
# OPTIMIZER (web version — returns results instead of plotting live)
# ============================================================

def run_optimization(plate_w, plate_h, thickness, bolts, col_fp,
                     load_kN, volfrac, mesh_density, max_iter,
                     progress_bar, status_text, iter_placeholder):
    """Run SIMP optimization and return results dict."""

    nelx = max(int(plate_w * mesh_density), 10)
    nely = max(int(plate_h * mesh_density), 10)
    elem_size_x = plate_w / nelx
    elem_size_y = plate_h / nely
    rmin_mm = 3.0 * max(elem_size_x, elem_size_y)
    rmin = rmin_mm / max(elem_size_x, elem_size_y)
    penal = 3.0
    ft = 1
    Emin, Emax = 1e-9, 1.0
    ndof = 2 * (nelx + 1) * (nely + 1)

    x = volfrac * np.ones(nelx * nely, dtype=float)
    xold = x.copy()
    xPhys = x.copy()
    g = 0

    KE = lk()
    edofMat = np.zeros((nelx * nely, 8), dtype=int)
    for elx in range(nelx):
        for ely in range(nely):
            el = ely + elx * nely
            n1 = (nely + 1) * elx + ely
            n2 = (nely + 1) * (elx + 1) + ely
            edofMat[el, :] = np.array([2*n1+2, 2*n1+3, 2*n2+2, 2*n2+3,
                                        2*n2, 2*n2+1, 2*n1, 2*n1+1])

    iK = np.kron(edofMat, np.ones((8, 1))).flatten()
    jK = np.kron(edofMat, np.ones((1, 8))).flatten()

    # Filter
    nfilter = int(nelx * nely * ((2 * (np.ceil(rmin) - 1) + 1) ** 2))
    iH = np.zeros(nfilter)
    jH = np.zeros(nfilter)
    sH = np.zeros(nfilter)
    cc = 0
    for i in range(nelx):
        for j in range(nely):
            row = i * nely + j
            kk1 = int(np.maximum(i - (np.ceil(rmin) - 1), 0))
            kk2 = int(np.minimum(i + np.ceil(rmin), nelx))
            ll1 = int(np.maximum(j - (np.ceil(rmin) - 1), 0))
            ll2 = int(np.minimum(j + np.ceil(rmin), nely))
            for k in range(kk1, kk2):
                for l in range(ll1, ll2):
                    col = k * nely + l
                    fac = rmin - np.sqrt((i-k)**2 + (j-l)**2)
                    iH[cc] = row
                    jH[cc] = col
                    sH[cc] = np.maximum(0.0, fac)
                    cc += 1
    H = coo_matrix((sH, (iH, jH)), shape=(nelx*nely, nelx*nely)).tocsc()
    Hs = H.sum(1)

    # Boundary conditions
    fixed_dofs = []
    bolt_radius_elem = max(1, int(round(
        min(plate_w, plate_h) * 0.03 / max(elem_size_x, elem_size_y))))
    for bx, by in bolts:
        cnx = int(round(bx / elem_size_x))
        cny = int(round(by / elem_size_y))
        for dx in range(-bolt_radius_elem, bolt_radius_elem + 1):
            for dy in range(-bolt_radius_elem, bolt_radius_elem + 1):
                if dx*dx + dy*dy <= bolt_radius_elem*bolt_radius_elem:
                    nnx = max(0, min(cnx + dx, nelx))
                    nny = max(0, min(cny + dy, nely))
                    node = nnx * (nely + 1) + nny
                    fixed_dofs.extend([2*node, 2*node+1])
    fixed = np.unique(np.array(fixed_dofs, dtype=int))
    dofs = np.arange(ndof)
    free = np.setdiff1d(dofs, fixed)

    # Loads
    f = np.zeros((ndof, 1))
    cx1, cy1, cx2, cy2 = col_fp
    load_nodes = []
    for nx_i in range(nelx + 1):
        for ny_i in range(nely + 1):
            node_x = nx_i * elem_size_x
            node_y = ny_i * elem_size_y
            if cx1 <= node_x <= cx2 and cy1 <= node_y <= cy2:
                load_nodes.append(nx_i * (nely + 1) + ny_i)
    if len(load_nodes) == 0:
        nx_c = max(0, min(int(round((plate_w/2) / elem_size_x)), nelx))
        ny_c = max(0, min(int(round((plate_h/2) / elem_size_y)), nely))
        load_nodes = [nx_c * (nely + 1) + ny_c]
    load_per_node = (load_kN * 1000) / len(load_nodes)
    for node in load_nodes:
        f[2 * node + 1, 0] += load_per_node

    # Passive elements
    passive_solid = np.zeros(nelx * nely, dtype=bool)
    bolt_passive_radius = rmin_mm * 0.4
    for elx in range(nelx):
        for ely in range(nely):
            ex_c = (elx + 0.5) * elem_size_x
            ey_c = (ely + 0.5) * elem_size_y
            for bx, by in bolts:
                dist = np.sqrt((ex_c - bx)**2 + (ey_c - by)**2)
                if dist < bolt_passive_radius:
                    passive_solid[ely + elx * nely] = True

    passive_frac = np.sum(passive_solid) / (nelx * nely)
    if passive_frac >= volfrac:
        volfrac = passive_frac + 0.1

    x[passive_solid] = 1.0
    xPhys[passive_solid] = 1.0

    # Optimization loop
    u = np.zeros((ndof, 1))
    loop = 0
    change = 1
    dv = np.ones(nelx * nely)
    dc = np.ones(nelx * nely)
    ce = np.ones(nelx * nely)
    obj_history = []
    log_lines = []

    t_start = time.time()

    while change > 0.01 and loop < max_iter:
        loop += 1

        sK = ((KE.flatten()[np.newaxis]).T * (Emin + xPhys**penal * (Emax-Emin))).flatten(order='F')
        K = coo_matrix((sK, (iK, jK)), shape=(ndof, ndof)).tocsc()
        K = K[free, :][:, free]
        u[free, 0] = spsolve(K, f[free, 0])

        ce[:] = (np.dot(u[edofMat].reshape(nelx*nely, 8), KE) *
                 u[edofMat].reshape(nelx*nely, 8)).sum(1)
        obj = ((Emin + xPhys**penal * (Emax-Emin)) * ce).sum()
        dc[:] = (-penal * xPhys**(penal-1) * (Emax-Emin)) * ce
        dv[:] = np.ones(nelx * nely)

        if ft == 1:
            dc[:] = np.asarray(H * (dc[np.newaxis].T / Hs))[:, 0]
            dv[:] = np.asarray(H * (dv[np.newaxis].T / Hs))[:, 0]

        xold[:] = x
        (x[:], g) = oc(nelx, nely, x, volfrac, dc, dv, g, passive_solid)
        x[passive_solid] = 1.0

        if ft == 1:
            xPhys[:] = np.asarray(H * x[np.newaxis].T / Hs)[:, 0]
        xPhys[passive_solid] = 1.0

        change = np.linalg.norm(x.reshape(nelx*nely,1) - xold.reshape(nelx*nely,1), np.inf)
        obj_history.append(obj)

        line = f"  it: {loop:4d}  obj: {obj:12.1f}  vol: {np.mean(xPhys):.3f}  ch: {change:.4f}"
        log_lines.append(line)

        # Update UI periodically
        if loop % 3 == 0 or change <= 0.01 or loop == max_iter:
            progress_bar.progress(min(loop / max_iter, 1.0))
            status_text.markdown(
                f'<div class="status-running">⏳ Iteration {loop}/{max_iter} — '
                f'Volume: {np.mean(xPhys)*100:.1f}% — Change: {change:.4f}</div>',
                unsafe_allow_html=True
            )
            iter_placeholder.code("\n".join(log_lines[-20:]), language=None)

    elapsed = time.time() - t_start

    return {
        'xPhys': xPhys,
        'nelx': nelx,
        'nely': nely,
        'obj_history': obj_history,
        'final_obj': obj,
        'final_vol': np.mean(xPhys),
        'iterations': loop,
        'elapsed': elapsed,
        'plate_w': plate_w,
        'plate_h': plate_h,
        'thickness': thickness,
        'bolts': bolts,
        'col_fp': col_fp,
        'log_lines': log_lines,
    }


def draw_result_figure(result, col_type):
    xPhys = result['xPhys']
    nelx, nely = result['nelx'], result['nely']
    plate_w, plate_h = result['plate_w'], result['plate_h']
    bolts = result['bolts']
    cx1, cy1, cx2, cy2 = result['col_fp']
    obj_history = result['obj_history']

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    # Topology result
    im = axes[0].imshow(-xPhys.reshape((nelx, nely)).T, cmap='gray',
                         interpolation='none', norm=colors.Normalize(vmin=-1, vmax=0),
                         extent=[0, plate_w, plate_h, 0])
    axes[0].set_title("Optimized Base Plate", fontsize=12, fontweight='bold')
    axes[0].set_xlabel("Width (mm)")
    axes[0].set_ylabel("Height (mm)")

    for bx, by in bolts:
        axes[0].plot(bx, by, 'o', markersize=7, markeredgecolor='red',
                     markerfacecolor='none', markeredgewidth=2)

    if col_type == 'Circular':
        r = (cx2 - cx1) / 2
        circ = plt.Circle((plate_w/2, plate_h/2), r, linewidth=2,
                           edgecolor='cyan', facecolor='none', linestyle='--')
        axes[0].add_patch(circ)
    else:
        col_rect = Rectangle((cx1, cy1), cx2-cx1, cy2-cy1, linewidth=2,
                              edgecolor='cyan', facecolor='none', linestyle='--')
        axes[0].add_patch(col_rect)

    # Convergence
    axes[1].plot(range(1, len(obj_history)+1), obj_history, 'b-', linewidth=1.5)
    axes[1].set_title("Convergence", fontsize=12, fontweight='bold')
    axes[1].set_xlabel("Iteration")
    axes[1].set_ylabel("Compliance")
    axes[1].grid(True, alpha=0.3)
    fig.tight_layout()
    return fig


# ============================================================
# SIDEBAR — INPUT PARAMETERS
# ============================================================

with st.sidebar:
    st.markdown("## ⚙️ Configuration")
    st.caption("Adjust these settings, then click **Run Optimization** on the main page.")

    # --- Plate ---
    st.markdown("### 📐 Plate Dimensions")
    st.caption("The flat steel plate that sits on top of the concrete foundation.")
    plate_type = st.selectbox("Plate Type", ["Square", "Rectangular"],
                               help="Square plates are most common. Use rectangular for wide-flange columns or tight spaces.")
    if plate_type == "Square":
        side = st.slider("Side Length (mm)", 100, 800, 400, step=10,
                          help="Typical range: 200-600 mm for small/medium columns.")
        plate_w, plate_h = float(side), float(side)
    else:
        plate_w = float(st.slider("Width (mm)", 100, 1000, 400, step=10,
                                    help="Horizontal dimension of the plate."))
        plate_h = float(st.slider("Height (mm)", 100, 1000, 300, step=10,
                                    help="Vertical dimension of the plate."))
    thickness = st.slider("Thickness (mm)", 10, 80, 25, step=1,
                           help="Plate thickness. Common range: 20-50 mm. Thicker = stronger but heavier.")

    st.markdown("---")

    # --- Column ---
    st.markdown("### 🏗️ Column")
    st.caption("The vertical steel member (post) that sits on the plate.")
    col_type = st.selectbox("Column Type", ["Square", "Rectangular", "Circular"],
                             help="Match this to your actual column shape: HSS square/rectangular tubes or circular pipes.")
    if col_type == "Square":
        col_side = st.slider("Column Side (mm)", 50, int(min(plate_w, plate_h)*0.8), 150, step=10,
                              help="Width of one face of the square column (e.g. HSS 150x150).")
        col_size = float(col_side)
    elif col_type == "Rectangular":
        col_cw = st.slider("Column Width (mm)", 50, int(plate_w*0.8), 200, step=10,
                            help="The wider dimension of the rectangular column.")
        col_ch = st.slider("Column Height (mm)", 50, int(plate_h*0.8), 150, step=10,
                            help="The narrower dimension of the rectangular column.")
        col_size = (float(col_cw), float(col_ch))
    else:
        col_dia = st.slider("Column Diameter (mm)", 50, int(min(plate_w, plate_h)*0.8), 150, step=10,
                             help="Outer diameter of the circular pipe column.")
        col_size = float(col_dia)

    col_fp = get_column_footprint(col_type, col_size, plate_w, plate_h)

    st.markdown("---")

    # --- Bolts ---
    st.markdown("### 🔩 Bolt Pattern")
    st.caption("Anchor bolts that fasten the plate to the foundation.")
    pattern = st.selectbox("Pattern", ["4-corner", "4-wide", "6-bolt", "8-bolt"],
                            help="4-corner: standard for light loads. 6 or 8 bolts: for heavier loads or moment connections.")
    edge_dist_auto = st.checkbox("Auto edge distance", value=True,
                                  help="Automatically places bolts at 15% of plate width from edges (standard practice).")
    if edge_dist_auto:
        edge_dist = None
    else:
        edge_dist = float(st.slider("Edge Distance (mm)", 10, int(min(plate_w, plate_h)*0.3), 45, step=5,
                                     help="Distance from bolt center to nearest plate edge."))
    bolts = get_bolt_pattern(pattern, plate_w, plate_h, edge_dist)

    st.markdown("---")

    # --- Loading ---
    st.markdown("### ⬇️ Loading")
    st.caption("Downward force from the column onto the plate.")
    load_kN = st.slider("Vertical Load (kN)", 10, 1000, 200, step=10,
                         help="Total compressive load. 1 kN ≈ 225 lbs. A typical small building column might carry 100-500 kN.")

    st.markdown("---")

    # --- Optimization ---
    st.markdown("### 🎯 Optimization")
    st.caption("Controls for the optimization algorithm.")
    volfrac = st.slider("Volume Fraction", 0.1, 0.8, 0.4, step=0.05,
                         help="How much material to keep. 0.4 = keep 40% of the plate, remove 60%. Lower = lighter but weaker.")
    mesh_density = st.select_slider("Mesh Density",
                                     options=[0.2, 0.3, 0.4, 0.5, 0.75, 1.0],
                                     value=0.3,
                                     help="Elements per mm. 0.3 is a good balance. Higher = more detailed result but much slower (0.5+ may take minutes).")
    max_iter = st.slider("Max Iterations", 50, 500, 200, step=25,
                          help="Maximum optimization cycles. 200 is usually enough. Increase if result looks rough.")


# ============================================================
# MAIN AREA — WHAT IS A BASE PLATE?
# ============================================================

# Educational section
with st.expander("🤔 What is a base plate? (Click to learn)", expanded=True):
    edu_col1, edu_col2 = st.columns([1, 1])

    with edu_col1:
        st.markdown("#### What You're Designing")
        illust_fig = draw_baseplate_illustration()
        st.pyplot(illust_fig, use_container_width=True)
        plt.close(illust_fig)

    with edu_col2:
        st.markdown("#### How It Works")
        st.markdown("""
        A **base plate** is a flat steel plate welded to the bottom of a steel column.
        It spreads the column's load over a larger area of the concrete foundation
        and is fastened down with **anchor bolts**.

        **This tool finds the optimal shape** — it removes material where it isn't
        needed, giving you a lighter plate that's still strong enough.
        """)

        st.markdown("#### Who Is This For?")
        st.markdown("""
        <span class="use-case-pill">🏗️ Structural Engineers</span>
        <span class="use-case-pill">🎓 Engineering Students</span>
        <span class="use-case-pill">🏭 Steel Fabricators</span>
        <span class="use-case-pill">🔧 Makers & DIY Builders</span>
        <span class="use-case-pill">📐 Architects</span>
        """, unsafe_allow_html=True)

        st.markdown("")
        st.markdown("#### Real-World Uses")
        st.markdown("""
        - **Buildings** — column-to-foundation connections
        - **Steel canopies & carports** — post base plates
        - **Equipment mounts** — machine pedestals bolted to floor
        - **Sign poles & masts** — base attachment plates
        - **Handrail posts** — optimized mounting plates
        """)

st.markdown("")

# How to use — quick steps
with st.expander("📖 How to Use This Tool (Step-by-Step)"):
    st.markdown("""
    <div class="step-row"><span class="step-badge">1</span><strong>Set Plate Size</strong> — In the sidebar, choose square or rectangular plate and enter dimensions in mm.</div>
    <div class="step-row"><span class="step-badge">2</span><strong>Define Your Column</strong> — Pick column shape (square/rectangular/circular) and size. This is the steel post sitting on the plate.</div>
    <div class="step-row"><span class="step-badge">3</span><strong>Choose Bolt Pattern</strong> — Select how many anchor bolts and where they go. 4-corner is most common.</div>
    <div class="step-row"><span class="step-badge">4</span><strong>Set the Load</strong> — Enter the vertical compressive force in kN that the column pushes down.</div>
    <div class="step-row"><span class="step-badge">5</span><strong>Adjust Optimization</strong> — Volume fraction = how much material to keep (0.4 = 40%). Lower = lighter plate.</div>
    <div class="step-row"><span class="step-badge">6</span><strong>Run Optimization</strong> — Click the green button below and wait for the algorithm to find the best shape.</div>
    <div class="step-row"><span class="step-badge">7</span><strong>Download Results</strong> — Export as DXF (for SolidWorks/AutoCAD), SVG (for Tinkercad/laser cutting), or PNG image.</div>
    """, unsafe_allow_html=True)

st.markdown("---")

# Setup preview
st.markdown("### 📋 Your Current Setup")
st.caption("This shows the plate, column footprint (blue), and bolt positions (red) based on your sidebar settings.")

col1, col2 = st.columns([1, 1])

with col1:
    preview_fig = draw_setup_preview(plate_w, plate_h, bolts, col_fp, col_type)
    st.pyplot(preview_fig, use_container_width=True)
    plt.close(preview_fig)

with col2:
    st.markdown("#### 📊 Configuration Summary")
    nelx_est = max(int(plate_w * mesh_density), 10)
    nely_est = max(int(plate_h * mesh_density), 10)
    elem_size = plate_w / nelx_est

    st.markdown(f"""
    | Parameter | Value |
    |-----------|-------|
    | **Plate** | {plate_w:.0f} × {plate_h:.0f} × {thickness} mm |
    | **Column** | {col_type} |
    | **Bolts** | {len(bolts)} ({pattern}) |
    | **Load** | {load_kN} kN ({load_kN * 0.2248:.0f} lbs) |
    | **Volume Target** | {volfrac*100:.0f}% (remove {(1-volfrac)*100:.0f}% of material) |
    | **Mesh** | {nelx_est} × {nely_est} = {nelx_est*nely_est:,} elements |
    | **Element Size** | {elem_size:.2f} mm |
    """)

    st.markdown("**Bolt Positions (mm):**")
    bolt_text = "  ".join([f"B{i+1}:({bx:.1f},{by:.1f})" for i, (bx, by) in enumerate(bolts)])
    st.code(bolt_text, language=None)

    # Estimated time
    total_elem = nelx_est * nely_est
    if total_elem < 5000:
        time_est = "~10-30 seconds"
    elif total_elem < 20000:
        time_est = "~30-90 seconds"
    else:
        time_est = "~2-5 minutes"
    st.info(f"⏱️ Estimated run time: **{time_est}** ({total_elem:,} elements)")

st.markdown("---")

# ============================================================
# RUN BUTTON
# ============================================================

run_col1, run_col2, run_col3 = st.columns([1, 2, 1])
with run_col2:
    run_button = st.button("🚀 Run Optimization", use_container_width=True, type="primary")

if run_button:
    st.markdown("---")
    st.markdown("### ⏳ Optimization Progress")

    progress_bar = st.progress(0)
    status_text = st.empty()
    iter_placeholder = st.empty()

    status_text.markdown(
        '<div class="status-running">⏳ Setting up mesh and filter matrix...</div>',
        unsafe_allow_html=True
    )

    result = run_optimization(
        plate_w, plate_h, thickness, bolts, col_fp,
        load_kN, volfrac, mesh_density, max_iter,
        progress_bar, status_text, iter_placeholder
    )

    # Store in session
    st.session_state['result'] = result
    st.session_state['col_type'] = col_type

    progress_bar.progress(1.0)
    status_text.markdown(
        f'<div class="status-done">✅ Optimization complete in {result["iterations"]} iterations '
        f'({result["elapsed"]:.1f}s)</div>',
        unsafe_allow_html=True
    )

# ============================================================
# RESULTS DISPLAY
# ============================================================

if 'result' in st.session_state:
    result = st.session_state['result']
    col_type_r = st.session_state.get('col_type', 'Square')

    st.markdown("---")
    st.markdown("### 📈 Results")

    # Metrics row
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Iterations", result['iterations'])
    m2.metric("Final Volume", f"{result['final_vol']*100:.1f}%")
    m3.metric("Final Compliance", f"{result['final_obj']:.0f}")
    m4.metric("Time", f"{result['elapsed']:.1f}s")

    # Result figure
    result_fig = draw_result_figure(result, col_type_r)
    st.pyplot(result_fig, use_container_width=True)
    plt.close(result_fig)

    # Iteration log (collapsible)
    with st.expander("📜 Full Iteration Log"):
        st.code("\n".join(result['log_lines']), language=None)

    # ============================================================
    # EXPORT DOWNLOADS
    # ============================================================
    st.markdown("---")
    st.markdown("### 📥 Export Results")
    st.caption("Download the optimized plate shape to use in your CAD software, laser cutter, or 3D printer.")

    xPhys = result['xPhys']
    nelx, nely = result['nelx'], result['nely']
    scale = result['plate_w'] / nelx
    bolts_export = result.get('bolts', [])

    ex1, ex2, ex3 = st.columns(3)

    with ex1:
        dxf_bytes = export_dxf_bytes(xPhys, nelx, nely, scale=scale,
                                      bolt_positions=bolts_export, bolt_hole_diameter_mm=22.0)
        if dxf_bytes:
            st.download_button(
                "⬇️ Download DXF (SolidWorks)",
                data=dxf_bytes,
                file_name="baseplate_result.dxf",
                mime="application/dxf",
                use_container_width=True,
            )
        else:
            st.warning("Could not generate DXF")

    with ex2:
        svg_str = export_svg_string(xPhys, nelx, nely, scale=scale,
                                     bolt_positions=bolts_export, bolt_hole_diameter_mm=22.0)
        if svg_str:
            st.download_button(
                "⬇️ Download SVG (Tinkercad)",
                data=svg_str.encode('utf-8'),
                file_name="baseplate_result.svg",
                mime="image/svg+xml",
                use_container_width=True,
            )
        else:
            st.warning("Could not generate SVG")

    with ex3:
        # PNG of the result
        png_fig, png_ax = plt.subplots(figsize=(8, 8 * result['plate_h'] / result['plate_w']))
        png_ax.imshow(-xPhys.reshape((nelx, nely)).T, cmap='gray',
                       interpolation='none', norm=colors.Normalize(vmin=-1, vmax=0),
                       extent=[0, result['plate_w'], result['plate_h'], 0])
        png_ax.set_title("Optimized Base Plate")
        png_ax.set_xlabel("Width (mm)")
        png_ax.set_ylabel("Height (mm)")
        png_fig.tight_layout()
        png_buf = io.BytesIO()
        png_fig.savefig(png_buf, format='png', dpi=200, bbox_inches='tight')
        plt.close(png_fig)
        png_buf.seek(0)
        st.download_button(
            "⬇️ Download PNG Image",
            data=png_buf.getvalue(),
            file_name="baseplate_result.png",
            mime="image/png",
            use_container_width=True,
        )

# ============================================================
# GLOSSARY
# ============================================================
with st.expander("📚 Glossary — Key Terms Explained"):
    st.markdown("""
    | Term | Meaning |
    |------|---------|
    | **Base Plate** | A flat steel plate welded to the bottom of a column to spread load onto the foundation. |
    | **Anchor Bolt** | A bolt embedded in concrete that holds the base plate down. |
    | **Topology Optimization** | A computer method that finds the best material layout — keeps material where needed, removes where not. |
    | **SIMP Method** | "Solid Isotropic Material with Penalization" — the specific algorithm used here. Industry standard. |
    | **Volume Fraction** | Target percentage of material to keep (e.g., 0.4 = keep 40%). |
    | **Compliance** | A measure of structural flexibility. Lower compliance = stiffer/stronger design. |
    | **Mesh Density** | How many tiny elements the plate is divided into for analysis. More = finer detail but slower. |
    | **DXF** | Drawing Exchange Format — opens in AutoCAD, SolidWorks, Fusion 360, etc. |
    | **SVG** | Scalable Vector Graphics — opens in Tinkercad, Inkscape, browsers, laser cutters. |
    | **kN** | Kilonewton — unit of force. 1 kN ≈ 225 lbs ≈ 102 kg of weight. |
    """)

# ============================================================
# FOOTER
# ============================================================
st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #888; font-size: 0.8rem; padding: 1rem 0;">
    Base Plate Topology Optimizer · SIMP Method · Built with Streamlit & SciPy<br>
    Exports: DXF (SolidWorks/AutoCAD) · SVG (Tinkercad/Laser Cutting) · PNG<br>
    <em>No engineering degree required — just set, optimize, and build.</em>
</div>
""", unsafe_allow_html=True)
