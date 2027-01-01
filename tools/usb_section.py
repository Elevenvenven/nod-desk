"""Estimate odd-mode differential impedance of the uniform USB section only.
Quasi-static finite-volume solve. No connectors, lands, vias, etch taper or nearby pours.
With unit odd potential the pair centre is a virtual ground. Dimensions are in mm.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


def capacitance(x,y,trace,er,mask):
    # Unit voltage energy summed over finite-volume edges. Boundaries except
    # plane and symmetry axis are open (zero normal field).
    i=np.arange(trace.size).reshape(trace.shape)
    e=np.where(y[:-1] < .0994-1e-8,er,np.where(y[:-1] < .1523-1e-8,mask,1))
    dx,dy=np.diff(x),np.diff(y)
    def mean_edges(z):
        return (np.r_[z,0]+np.r_[0,z])/2
    a=np.r_[i[:-1,:].ravel(),i[:,:-1].ravel()]
    b=np.r_[i[1:,:].ravel(),i[:,1:].ravel()]
    w=np.r_[np.outer(1/dx,mean_edges(dy*e)).ravel(),np.outer(mean_edges(dx),e/dy).ravel()]
    g=coo_matrix((np.r_[w,w,-w,-w],(np.r_[a,b,a,b],np.r_[a,b,b,a])),shape=(i.size,i.size)).tocsr()
    v=trace.copy().astype(float).ravel()
    free=(~trace)
    free[0,:]=False
    free[:,0]=False
    u=free.ravel()
    v[u]=spsolve(g[u][:,u],-(g@v)[u])
    return 8.8541878128e-12*(v@(g@v))


def estimate(width, pitch, n):
    a,b=(pitch-width)/2,(pitch+width)/2
    def axis(values,samples):
        return np.concatenate(([0.],*[np.linspace(z,t,n*k+1)[1:] for z,t,k in zip(values,values[1:],samples)]))
    x=axis([0.,a-.12,a,b,b+.12,b+1.5],[22,10,16,10,25])
    y=axis([0.,.0994,.1344,.1523,.28,1.8],[10,5,3,10,23])
    t=((x>=a-1e-8)&(x<=b+1e-8))[:,None]&((y>=.0994-1e-8)&(y<=.1344+1e-8))[None,:]
    c0=capacitance(x,y,t,1.,1.)
    c=capacitance(x,y,t,4.05,3.8)
    return 2/(299792458*np.sqrt(c0*c))


if __name__=="__main__":
    # 1.90 mm centre distance between ESD pins, top traces above L2.
    results = [estimate(.19, 1.90, n) for n in (1,2,3)]
    print("C3 uniform section, ohms:", *[f"{z:.2f}" for z in results])
    if abs(results[-1] - results[-2]) > .5 or not 81 <= results[-1] <= 99:
        raise SystemExit("Check section convergence and geometry")
    print("Estimate only. No pad transitions, nearby metal or factory tolerances.")
