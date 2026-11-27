import sys, numpy as np
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from gerar_boneco import build, COLORS, mesh_arrays
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
P, color, ARM, J = build()
def hexrgb(h): return np.array([int(h[i:i+2],16)/255 for i in (1,3,5)])
def render(ax_angle, elev, out, explode=False, parts=None, W=900, H=1100):
    tris, cols = [], []
    a=np.radians(ax_angle); e=np.radians(elev)
    # camera: looking from direction
    Rz=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
    Rx=np.array([[1,0,0],[0,np.cos(e),-np.sin(e)],[0,np.sin(e),np.cos(e)]])
    R=Rx@Rz
    light=np.array([-0.4,-0.8,0.6]); light/=np.linalg.norm(light)
    for n,m in P.items():
        if parts and n not in parts: continue
        v,t=mesh_arrays(m)
        tri=v[t]
        nrm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); nrm/=np.maximum(np.linalg.norm(nrm,axis=1,keepdims=True),1e-9)
        sh=0.35+0.65*np.clip(nrm@light,0,1)
        c=hexrgb(COLORS[color[n]][0])
        tris.append(tri@R.T); cols.append(np.clip(c[None,:]*sh[:,None],0,1))
    T=np.concatenate(tris); C=np.concatenate(cols)
    # project: x right, z up, depth y (into screen)
    xs=T[:,:,0]; zs=T[:,:,2]; ds=T[:,:,1]
    xmin,xmax=xs.min()-5,xs.max()+5; zmin,zmax=zs.min()-5,zs.max()+5
    s=min(W/(xmax-xmin),H/(zmax-zmin))
    img=np.ones((H,W,3)); zb=np.full((H,W),np.inf)
    X=(xs-xmin)*s; Y=(zmax-zs)*s
    for i in range(len(T)):
        x0,x1,x2=X[i]; y0,y1,y2=Y[i]
        mnx=max(int(min(x0,x1,x2)),0); mxx=min(int(max(x0,x1,x2))+1,W-1)
        mny=max(int(min(y0,y1,y2)),0); mxy=min(int(max(y0,y1,y2))+1,H-1)
        if mxx<mnx or mxy<mny: continue
        den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(den)<1e-12: continue
        gx,gy=np.meshgrid(np.arange(mnx,mxx+1)+0.5,np.arange(mny,mxy+1)+0.5)
        l0=((y1-y2)*(gx-x2)+(x2-x1)*(gy-y2))/den
        l1=((y2-y0)*(gx-x2)+(x0-x2)*(gy-y2))/den
        l2=1-l0-l1
        msk=(l0>=0)&(l1>=0)&(l2>=0)
        if not msk.any(): continue
        d=l0*ds[i,0]+l1*ds[i,1]+l2*ds[i,2]
        sub=zb[mny:mxy+1,mnx:mxx+1]
        upd=msk&(d<sub)
        sub[upd]=d[upd]
        img[mny:mxy+1,mnx:mxx+1][upd]=C[i]
    plt.imsave(out,img)
import sys
out=sys.argv[1]
render(0,0,out+"/frente.png")
render(-35,12,out+"/tres_quartos.png")
render(90,0,out+"/lado.png")
