"""
FastAPI backend for Base Plate Topology Optimization
Serves the iOS app with optimization calculations and email functionality
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.ndimage import binary_dilation, binary_erosion, convolve
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
from typing import List, Tuple, Optional
import boto3
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import ezdxf
from shapely.geometry import Polygon
from shapely.ops import unary_union
import os

app = FastAPI(title="Base Plate Optimizer API")

# CORS middleware for iOS app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# AWS SES client
ses_client = boto3.client('ses', region_name='us-east-1')


class OptimizationRequest(BaseModel):
    plate_length: float
    plate_width: float
    column_size: float
    column_type: str
    bolt_rows: int
    bolt_cols: int  
    bolt_dia: float
    bolt_spacing_x: float
    bolt_spacing_y: float
    loading_type: str
    applied_load: float
    volfrac: float
    penal: float
    rmin: float
    email: EmailStr


class OptimizationResponse(BaseModel):
    success: bool
    message: str
    png_base64: Optional[str] = None
    dxf_base64: Optional[str] = None
    svg_data: Optional[str] = None


def run_optimization(params: OptimizationRequest) -> Tuple[np.ndarray, np.ndarray]:
    """Run SIMP topology optimization"""
    # Grid setup (lower resolution for faster Lambda performance)
    nelx = int(params.plate_length * 5)
    nely = int(params.plate_width * 5)
    
    # Material properties
    E0 = 1.0
    Emin = 1e-9
    nu = 0.3
    
    # Initialize
    x = np.ones((nely, nelx)) * params.volfrac
    
    # Passive elements (bolt holes)
    passive = np.zeros((nely, nelx), dtype=bool)
    hole_radius_cells = int((params.bolt_dia / 2) * 5)
    
    for i in range(params.bolt_rows):
        for j in range(params.bolt_cols):
            cx = int((params.plate_length / 2 - params.bolt_spacing_x * (params.bolt_cols - 1) / 2 + j * params.bolt_spacing_x) * 5)
            cy = int((params.plate_width / 2 - params.bolt_spacing_y * (params.bolt_rows - 1) / 2 + i * params.bolt_spacing_y) * 5)
            
            for ii in range(nely):
                for jj in range(nelx):
                    if (ii - cy)**2 + (jj - cx)**2 <= hole_radius_cells**2:
                        passive[ii, jj] = True
                        x[ii, jj] = 0.0
    
    # FE setup
    KE = lk()
    
    # Node numbers
    nodenrs = np.arange((nely + 1) * (nelx + 1)).reshape((nely + 1, nelx + 1))
    edofVec = (nodenrs[:-1, :-1] * 2).flatten()
    
    edofMat = np.zeros((nelx * nely, 8), dtype=int)
    for i in range(8):
        edofMat[:, i] = edofVec + [0, 1, 2*nely + 2, 2*nely + 3, 2*nely, 2*nely + 1, 0, 1][i]
    
    # DOF indices
    iK = np.kron(edofMat, np.ones((8, 1))).flatten().astype(int)
    jK = np.kron(edofMat, np.ones((1, 8))).flatten().astype(int)
    
    # Boundary conditions
    fixed_dofs = []
    if params.column_type == "Square":
        col_size_cells = int(params.column_size * 5)
        cx_start = (nelx - col_size_cells) // 2
        cx_end = cx_start + col_size_cells
        cy_start = (nely - col_size_cells) // 2
        cy_end = cy_start + col_size_cells
        
        for i in range(cy_start, cy_end + 1):
            for j in range(cx_start, cx_end + 1):
                node = i * (nelx + 1) + j
                fixed_dofs.extend([2 * node, 2 * node + 1])
    
    fixed_dofs = np.unique(fixed_dofs)
    all_dofs = np.arange(2 * (nely + 1) * (nelx + 1))
    free_dofs = np.setdiff1d(all_dofs, fixed_dofs)
    
    # Force vector
    F = np.zeros(2 * (nely + 1) * (nelx + 1))
    if params.loading_type == "Uniform distributed load":
        for i in range(nelx + 1):
            node = i
            F[2 * node + 1] = -params.applied_load / (nelx + 1)
    
    # Optimization loop
    loop = 0
    change = 1.0
    maxloop = 100
    
    while change > 0.01 and loop < maxloop:
        loop += 1
        xold = x.copy()
        
        # FE analysis
        sK = ((KE.flatten()[np.newaxis]).T * (Emin + (E0 - Emin) * x.flatten()**params.penal)).flatten(order='F')
        K = sp.coo_matrix((sK, (iK, jK))).tocsr()
        K = (K + K.T) / 2
        
        u = np.zeros(F.shape)
        u[free_dofs] = spla.spsolve(K[free_dofs, :][:, free_dofs], F[free_dofs])
        
        # Objective and sensitivity
        ce = np.zeros((nely, nelx))
        for ely in range(nely):
            for elx in range(nelx):
                n1 = ely * (nelx + 1) + elx
                n2 = n1 + 1
                n3 = n1 + nelx + 1
                n4 = n3 + 1
                edof = np.array([2*n1, 2*n1+1, 2*n2, 2*n2+1, 2*n4, 2*n4+1, 2*n3, 2*n3+1])
                ue = u[edof]
                ce[ely, elx] = ue.T @ KE @ ue
        
        dc = -params.penal * (E0 - Emin) * x**(params.penal - 1) * ce
        
        # Filter
        dc = apply_filter(dc, params.rmin, nelx, nely)
        
        # OC update
        x = oc_update(x, dc, params.volfrac, passive)
        
        change = np.max(np.abs(x - xold))
    
    return x, passive


def lk():
    """Element stiffness matrix"""
    E = 1.0
    nu = 0.3
    k = np.array([1/2-nu/6, 1/8+nu/8, -1/4-nu/12, -1/8+3*nu/8,
                  -1/4+nu/12, -1/8-nu/8, nu/6, 1/8-3*nu/8])
    KE = E / (1 - nu**2) * np.array([
        [k[0], k[1], k[2], k[3], k[4], k[5], k[6], k[7]],
        [k[1], k[0], k[7], k[6], k[5], k[4], k[3], k[2]],
        [k[2], k[7], k[0], k[5], k[6], k[3], k[4], k[1]],
        [k[3], k[6], k[5], k[0], k[7], k[2], k[1], k[4]],
        [k[4], k[5], k[6], k[7], k[0], k[1], k[2], k[3]],
        [k[5], k[4], k[3], k[2], k[1], k[0], k[7], k[6]],
        [k[6], k[3], k[4], k[1], k[2], k[7], k[0], k[5]],
        [k[7], k[2], k[1], k[4], k[3], k[6], k[5], k[0]]
    ])
    return KE


def apply_filter(dc, rmin, nelx, nely):
    """Apply density filter using convolution for efficiency"""
    # Create filter kernel
    kernel_size = int(2 * np.ceil(rmin) + 1)
    kernel = np.zeros((kernel_size, kernel_size))
    center = kernel_size // 2
    
    # Build radial filter kernel
    for i in range(kernel_size):
        for j in range(kernel_size):
            dist = np.sqrt((i - center)**2 + (j - center)**2)
            if dist < rmin:
                kernel[i, j] = rmin - dist
    
    # Apply convolution filter
    dcf_weighted = convolve(dc * kernel[center, center], kernel, mode='constant')
    dcf_kernel_sum = convolve(np.ones_like(dc), kernel, mode='constant')
    
    # Avoid division by zero
    dcf = np.divide(dcf_weighted, dcf_kernel_sum, where=dcf_kernel_sum != 0, out=np.zeros_like(dcf_weighted))
    return dcf


def oc_update(x, dc, volfrac, passive):
    """Optimality criteria update"""
    nely, nelx = x.shape
    l1, l2 = 0, 1e9
    move = 0.2
    
    while (l2 - l1) / (l1 + l2) > 1e-3:
        lmid = (l1 + l2) / 2
        xnew = np.maximum(0.0, np.maximum(x - move, np.minimum(1.0, np.minimum(x + move, x * np.sqrt(-dc / lmid)))))
        xnew[passive] = 0.0
        
        if np.sum(xnew) > volfrac * nelx * nely:
            l1 = lmid
        else:
            l2 = lmid
    
    return xnew


def generate_png(x: np.ndarray, passive: np.ndarray) -> str:
    """Generate PNG image and return as base64"""
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(-x, cmap='gray', interpolation='nearest')
    ax.set_title('Optimized Topology')
    ax.axis('off')
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150, bbox_inches='tight')
    buf.seek(0)
    plt.close(fig)
    
    return base64.b64encode(buf.read()).decode('utf-8')


def generate_dxf(x: np.ndarray, threshold: float = 0.5) -> bytes:
    """Generate DXF file"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    binary_design = (x > threshold).astype(int)
    nely, nelx = x.shape
    
    for ely in range(nely):
        for elx in range(nelx):
            if binary_design[ely, elx] == 1:
                points = [
                    (elx, nely - ely),
                    (elx + 1, nely - ely),
                    (elx + 1, nely - ely - 1),
                    (elx, nely - ely - 1)
                ]
                msp.add_lwpolyline(points, close=True)
    
    buf = io.BytesIO()
    doc.write(buf)
    buf.seek(0)
    return buf.read()


def generate_svg(x: np.ndarray, threshold: float = 0.5) -> str:
    """Generate SVG string"""
    binary_design = (x > threshold).astype(int)
    nely, nelx = x.shape
    
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{nelx}" height="{nely}" viewBox="0 0 {nelx} {nely}">\n'
    
    for ely in range(nely):
        for elx in range(nelx):
            if binary_design[ely, elx] == 1:
                svg += f'<rect x="{elx}" y="{nely - ely - 1}" width="1" height="1" fill="black"/>\n'
    
    svg += '</svg>'
    return svg


def send_email_with_files(email: str, png_data: bytes, dxf_data: bytes, svg_data: str):
    """Send email with attachments using AWS SES"""
    msg = MIMEMultipart()
    msg['Subject'] = 'Your Base Plate Topology Optimization Results'
    msg['From'] = 'noreply@yourdomain.com'  # Must be verified in SES
    msg['To'] = email
    
    body = MIMEText('Thank you for using the Base Plate Optimizer! Your optimized design files are attached.', 'plain')
    msg.attach(body)
    
    # Attach PNG
    png_attachment = MIMEApplication(png_data)
    png_attachment.add_header('Content-Disposition', 'attachment', filename='optimized_design.png')
    msg.attach(png_attachment)
    
    # Attach DXF
    dxf_attachment = MIMEApplication(dxf_data)
    dxf_attachment.add_header('Content-Disposition', 'attachment', filename='optimized_design.dxf')
    msg.attach(dxf_attachment)
    
    # Attach SVG
    svg_attachment = MIMEApplication(svg_data.encode('utf-8'))
    svg_attachment.add_header('Content-Disposition', 'attachment', filename='optimized_design.svg')
    msg.attach(svg_attachment)
    
    try:
        response = ses_client.send_raw_email(
            Source=msg['From'],
            Destinations=[email],
            RawMessage={'Data': msg.as_string()}
        )
        return True
    except Exception as e:
        print(f"Email send error: {e}")
        return False


@app.get("/")
def read_root():
    return {"message": "Base Plate Optimizer API", "version": "1.0"}


@app.post("/optimize", response_model=OptimizationResponse)
async def optimize(request: OptimizationRequest):
    """Run optimization and email results to user"""
    try:
        # Run optimization
        x, passive = run_optimization(request)
        
        # Generate files
        png_base64 = generate_png(x, passive)
        dxf_bytes = generate_dxf(x)
        svg_data = generate_svg(x)
        
        # Convert for email
        png_bytes = base64.b64decode(png_base64)
        
        # Send email
        email_sent = send_email_with_files(
            request.email,
            png_bytes,
            dxf_bytes,
            svg_data
        )
        
        if email_sent:
            message = f"Optimization complete! Files sent to {request.email}"
        else:
            message = "Optimization complete but email failed to send"
        
        return OptimizationResponse(
            success=True,
            message=message,
            png_base64=png_base64,
            dxf_base64=base64.b64encode(dxf_bytes).decode('utf-8'),
            svg_data=svg_data
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
