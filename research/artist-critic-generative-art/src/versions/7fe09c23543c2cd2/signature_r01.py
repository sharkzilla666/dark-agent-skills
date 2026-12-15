#!/usr/bin/env python3
"""DS r01: three data-consequential material studies. No network, subprocess or tuning.
Run with the workspace interpreter: python -B signature_r01.py --job /abs/job.json
Numeric-only inspection: python -B signature_r01.py --numeric /abs/inputs /abs/report.json
"""
import argparse, hashlib, io, json, math, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import scipy
from scipy import signal, ndimage
from PIL import Image, ImageDraw, ImageFilter
import PIL

VARIANTS=('phase_porcelain','memory_copper','scale_folio')
FS=128.0
N=512
BANDS=((2.5,.75),(4.5,1.0),(7.5,1.5),(12.,2.0))
# Fixed engineering units: arbitrary input units; no per-image min/max normalization.
SETTINGS={
 'version':'DS-r01','sample_rate_hz':FS,'samples':N,'units':'arbitrary signal units',
 'boundary':'periodic for all FFT operations; steady periodic state for resonators',
 'input_scaling':'unmodified; no per-image, per-channel or histogram normalization',
 'phase':{'lowpass':'exp(-(abs(f)/12)**4), DC retained','analytic':'scipy.signal.hilbert',
          'crossproduct_scale':.7,'width_envelope_scale':1.5,'time_samples':1024,
          'cross_sections':8,'projection_pixels_per_unit':174,
          'description':'Three conjugate products z_i*conj(z_j); real/imag form XY, envelope difference and common time loop form Z. Rounded cross-section ribbons.'},
 'memory':{'saturator':'tanh(x/2.3)','resonance_hz':[3.25,4.25,5.5],
           'decay_seconds':[.11,.21,.38],'pole_radius':'exp(-1/(128*tau))',
           'recurrence':'q[n]=r*exp(2j*pi*fc/128)*q[n-1]+(1-r)*tanh(x[n]/2.3)',
           'approx_full_3db_bandwidth_hz':[1/(np.pi*t) for t in [.11,.21,.38]],
           'boundary':'exact periodic solution via DFT transfer function',
           'surface':'sum of three translated radial readouts of complex resonant states; radial argument 0..4 seconds, no periodic tiling outside radius 1.6',
           'grid':1024,'normal_gain':1.0,'contour_phase_per_height':93},
 'scale':{'bands_hz':[list(v) for v in BANDS],
          'filter':'positive-frequency Gaussian exp(-.5*((f-center)/sigma)**2), DC zero, positive bins doubled',
          'nonlinearity':'modulus then geometric mean across three channels; tanh compression at geometry mapping',
          'band_equalization':'divide by fixed development pooled RMS analytic magnitude per band; constants recorded in source and numeric report',
          'windows':20,'window_seconds':.2,'temporal_pool':'periodic Gaussian sigma 1 sample before 20 disjoint summaries',
          'spatial_rule':'time progresses along open elliptical spiral; each band creates one curved, incised lamina; local envelope controls width and cross-channel balance bends the spine',
          'not_scattering':'single filter-bank modulus coincidence; no cascaded scattering, invariance theorem or learned representation claimed'},
 'render':{'engine':'NumPy/SciPy feature extraction; Pillow 3x polygon rasterization / 2x relief rasterization',
           'editable':'OpenRaster layers for all; individual shaded SVG mesh faces for phase and scale',
           'svg_limit':'SVG contains geometry, facet colors and background; approximate polygon geometry counterpart, without raster contact shadow or antialiasing. ORA is the composed raster project.',
           'randomness':'seed affects relief micrograin only, not measurements or composition',
           'view':'static, no animations, no automatic sweep','gamma':'artist RGB shading; not a radiometrically calibrated renderer'}
}
# Fixed from pooled development analytic magnitudes; no artwork was rendered during calibration.
BAND_SCALE=np.array([0.4878187773415143, 0.689227108617297, 0.43032653829607986, 0.4219405158259117])

def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write_json(p,obj): Path(p).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
def unit(v): return v/(np.linalg.norm(v,axis=-1,keepdims=True)+1e-12)
def bands(x):
    f=np.fft.fftfreq(N,1/FS)
    X=np.fft.fft(x,axis=-1)
    return np.array([np.fft.ifft(X*(2*(f>0)*np.exp(-.5*((f-c)/s)**2)),axis=-1) for c,s in BANDS])
def feature_set(x):
    f=np.fft.fftfreq(N,1/FS)
    low=np.fft.ifft(np.fft.fft(x)*np.exp(-(np.abs(f)/12.)**4)).real
    z=signal.hilbert(low,axis=-1)
    q=np.array([z[i]*np.conj(z[(i+1)%3]) for i in range(3)])
    states=[]
    sat=np.tanh(x/2.3)
    for i,(fc,tau) in enumerate(zip([3.25,4.25,5.5],[.11,.21,.38])):
        p=np.exp(-1/(FS*tau))*np.exp(2j*np.pi*fc/FS)
        H=(1-abs(p))/(1-p*np.exp(-2j*np.pi*f/FS))
        states.append(np.fft.ifft(np.fft.fft(sat[i])*H))
    states=np.array(states)
    b=bands(x)
    coincidence=np.cbrt(np.prod(np.abs(b),axis=1))/BAND_SCALE[:,None]
    coincidence=ndimage.gaussian_filter1d(coincidence,1.,axis=-1,mode='wrap')
    return {'analytic':z,'cross':q,'resonators':states,'bands':b,'coincidence':coincidence}
def summary(x,F):
    out={'rms':np.sqrt(np.mean(x*x,axis=1)).tolist(),'max_abs':np.max(np.abs(x),axis=1).tolist(),
         'cross_phase_weighted_resultant':[], 'crossproduct_rms':np.sqrt(np.mean(abs(F['cross'])**2,axis=1)).tolist(),
         'resonator_max_abs':abs(F['resonators']).max(axis=1).tolist(),
         'resonator_rms':np.sqrt(np.mean(abs(F['resonators'])**2,axis=1)).tolist(),
         'coincidence_mean':F['coincidence'].mean(axis=1).tolist(),
         'coincidence_max':F['coincidence'].max(axis=1).tolist(),
         'coincidence_concentration':[]}
    for q in F['cross']:
        out['cross_phase_weighted_resultant'].append(float(abs(q.sum())/(abs(q).sum()+1e-15)))
    for a in F['coincidence']:
        out['coincidence_concentration'].append(float(np.sum(a*a)/(np.sum(a)**2+1e-15)*N))
    return out

def interp_periodic(a,t):
    n=a.shape[-1]; u=np.mod(t,1)*n; i=np.floor(u).astype(int); v=u-i
    return a[...,i]*(1-v)+a[...,(i+1)%n]*v

def png_bytes(im):
    b=io.BytesIO(); im.save(b,format='PNG'); return b.getvalue()
def save_ora(path,layers,merged):
    # OpenRaster's stack is ordered top to bottom; layer list supplied bottom to top.
    root=ET.Element('image',{'w':str(merged.width),'h':str(merged.height),'name':'Data signature DS r01','version':'0.0.1'})
    stack=ET.SubElement(root,'stack')
    with zipfile.ZipFile(path,'w') as z:
        z.writestr('mimetype','image/openraster',compress_type=zipfile.ZIP_STORED)
        for j,(name,im,visible) in enumerate(reversed(layers)):
            src=f'data/layer-{j:02d}.png'
            z.writestr(src,png_bytes(im.convert('RGBA')))
            ET.SubElement(stack,'layer',{'name':name,'src':src,'opacity':'1.0','visibility':'visible' if visible else 'hidden','composite-op':'svg:src-over','x':'0','y':'0'})
        z.writestr('stack.xml',ET.tostring(root,encoding='utf-8',xml_declaration=True))
        z.writestr('mergedimage.png',png_bytes(merged))
        thumb=merged.copy();thumb.thumbnail((256,256));z.writestr('Thumbnails/thumbnail.png',png_bytes(thumb))

def base_image(color,size=512): return Image.new('RGBA',(size,size),tuple(color)+(255,))
def rgb_hex(rgb): return '#'+''.join(f'{int(np.clip(v,0,255)):02x}' for v in rgb)
def project(points):
    # Fixed orthographic view: preserves the same physical scale for both datasets.
    R=np.array([[.924,-.271,.270],[.354,.873,-.335],[-.145,.405,.903]])
    p=np.asarray(points)@R.T
    return np.stack((256+174*p[...,0],256-174*p[...,1],p[...,2]),axis=-1)
def shade(normal,base,rough=.6):
    l=unit(np.array([-.45,.6,1.])); n=unit(np.asarray(normal)); diffuse=abs(n@l)
    spec=max(0.,abs(n@unit(np.array([-.25,.35,1.8]))))**24
    return np.clip(np.array(base)*(.38+.64*diffuse)+spec*rough*100,0,255)
def polygon_art(out,polys,bg,groups):
    S=3
    background=base_image(bg)
    obj=Image.new('RGBA',(512*S,512*S),(0,0,0,0)); d=ImageDraw.Draw(obj)
    ordered=sorted(polys,key=lambda v:v[0])
    svg=['<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="512" height="512" viewBox="0 0 512 512">',f'<rect width="512" height="512" fill="{rgb_hex(bg)}"/>','<g id="editable-material-facets">']
    bounds=[]
    for idx,(depth,xy,color,group) in enumerate(ordered):
        coords=[(float(v[0]),float(v[1])) for v in xy]
        d.polygon([(int(round(a*S)),int(round(b*S))) for a,b in coords],fill=tuple(int(v) for v in color)+(255,))
        pts=' '.join(f'{a:.4f},{b:.4f}' for a,b in coords)
        svg.append(f'<polygon id="{group}-{idx}" points="{pts}" fill="{rgb_hex(color)}"/>')
        bounds.extend(coords)
    svg+=['</g></svg>']; (out/'editable-scene.svg').write_text('\n'.join(svg))
    obj=obj.resize((512,512),Image.Resampling.LANCZOS)
    shadow=Image.new('RGBA',(512,512),(0,0,0,0)); a=obj.getchannel('A').filter(ImageFilter.GaussianBlur(8))
    a=a.point(lambda v:round(v*.16)); shadow.paste((10,10,16,255),(3,9),a)
    merged=Image.alpha_composite(Image.alpha_composite(background,shadow),obj)
    layers=[('Background',background,True),('Soft contact shadow',shadow,True),('Shaded data facets - edit SVG for individual geometry',obj,True)]
    save_ora(out/'editable-project.ora',layers,merged)
    merged.convert('RGB').save(out/'frame-00.png')
    b=np.array(bounds)
    return {'polygon_count':len(polys),'bounds_xy': [b.min(axis=0).tolist(),b.max(axis=0).tolist()],
            'out_of_frame_vertices':int(np.any((b<0)|(b>512),axis=1).sum()),'layer_names':[v[0] for v in layers]}

def render_phase(out,F,seed):
    z=signal.resample(F['analytic'],1024,axis=-1)
    t=np.arange(1024)/1024
    colors=[np.array([226,103,65]),np.array([71,153,152]),np.array([231,215,175])]
    polys=[]
    for pair in range(3):
        i,j=pair,(pair+1)%3
        q=z[i]*np.conj(z[j]); a=np.sqrt(abs(z[i])*abs(z[j]))
        C=np.stack((.91*np.tanh(q.real/.7),.80*np.tanh(q.imag/.7),
                    .28*np.tanh((abs(z[i])-abs(z[j]))/1.5)+.22*np.sin(2*np.pi*t+pair*.8)),axis=-1)
        # True tube cross-section around a data trajectory; finite tubular surface, not a line plot.
        tangent=unit(np.roll(C,-1,axis=0)-np.roll(C,1,axis=0))
        normal=unit(np.cross(tangent,np.tile([.17,.23,1.],(len(C),1))))
        binormal=unit(np.cross(tangent,normal))
        width=.009+.035*np.sqrt(np.tanh(a/1.5))
        ring=np.arange(8)*2*np.pi/8
        verts=C[:,None,:]+width[:,None,None]*(np.cos(ring)[None,:,None]*normal[:,None,:]+.42*np.sin(ring)[None,:,None]*binormal[:,None,:])
        proj=project(verts)
        for k in range(len(C)):
            nxt=(k+1)%len(C)
            for v in range(8):
                w=(v+1)%8
                tri=np.array([verts[k,v],verts[k,w],verts[nxt,w],verts[nxt,v]])
                normalface=np.cross(tri[1]-tri[0],tri[3]-tri[0])
                col=shade(normalface,colors[pair],.65)
                xy=np.array([proj[k,v,:2],proj[k,w,:2],proj[nxt,w,:2],proj[nxt,v,:2]])
                depth=float(np.mean([proj[k,v,2],proj[nxt,w,2]]))
                polys.append((depth,xy,col,f'pair{pair}'))
    return polygon_art(out,polys,[239,235,220],3)

def render_memory(out,F,seed):
    size=1024
    yy,xx=np.mgrid[:size,:size]; X=(xx-size/2)/(size*.35); Y=(yy-size/2)/(size*.35)
    theta=np.arctan2(Y,X); radius=np.sqrt((X*.94)**2+(Y*1.08)**2)
    env=np.mean(abs(F['analytic']),axis=0)
    edge=1.02+.14*np.tanh(interp_periodic(env,(theta+np.pi)/(2*np.pi))/1.8)
    mask=np.clip((edge-radius)*size*.35,0,1)
    centers=[(-.36,-.24),(.34,-.12),(.03,.43)]
    field=np.zeros_like(X); components=[]
    for i,(cx,cy) in enumerate(centers):
        dx=X-cx;dy=Y-cy;r=np.hypot(dx,dy);ang=np.arctan2(dy,dx)
        # Radial time 0..4 sec; angular perturbation is fixed and sub-window scale.
        u=np.clip((r+.035*np.sin(ang*(i+2)))/1.6,0,.999999)
        s=interp_periodic(F['resonators'][i],u)
        component=np.tanh(8*s.real+2*abs(s))*np.exp(-.5*(r/1.3)**4)
        components.append(component);field+=component/3
    # The exact relief is bounded by construction, avoiding per-image contrast fitting.
    height=.17*field+.015*np.tanh(interp_periodic(env,(theta+np.pi)/(2*np.pi))/1.8)
    gy,gx=np.gradient(height,2/(size*.7))
    normals=unit(np.stack((-gx,-gy,np.ones_like(X)),axis=-1))
    light=unit(np.array([-.5,-.6,1.])); lambert=np.clip(normals@light,0,1)
    half=unit(np.array([-.25,-.3,1.8])); spec=np.clip(normals@half,0,1)**38
    base=np.array([169,86,47]); color=base[None,None,:]*(.23+.91*lambert[...,None])+np.array([123,151,158])[None,None,:]*spec[...,None]*.65
    rng=np.random.default_rng(seed);grain=rng.normal(0,.48,(size,size,1))
    color=np.clip(color+grain,0,255)
    relief=Image.fromarray(np.dstack((color,mask*255)).astype('uint8'),'RGBA').resize((512,512),Image.Resampling.LANCZOS)
    # Narrow contour engravings preserve a second, fine spatial scale, with fixed height spacing.
    contour=np.exp(-((np.sin(height*93))/.10)**2)
    inkalpha=contour*mask*.27
    ink=np.zeros((size,size,4),dtype=np.uint8);ink[...,:3]=[247,189,121];ink[...,3]=(inkalpha*255).astype(np.uint8)
    lines=Image.fromarray(ink,'RGBA').resize((512,512),Image.Resampling.LANCZOS)
    bg=base_image([16,27,31]);shadow=Image.new('RGBA',(512,512),(0,0,0,0));m=relief.getchannel('A').filter(ImageFilter.GaussianBlur(9)).point(lambda p:int(p*.7));shadow.paste((0,0,0,255),(6,9),m)
    merged=bg.copy()
    for layer in [shadow,relief,lines]:merged=Image.alpha_composite(merged,layer)
    layers=[('Background',bg,True),('Soft relief shadow',shadow,True),('Resonant copper relief',relief,True),('Height contour glints',lines,True)]
    for i,c in enumerate(components):
        g=np.clip(127+100*c,0,255).astype(np.uint8);im=Image.fromarray(g,'L').resize((512,512),Image.Resampling.LANCZOS).convert('RGBA');layers.append((f'Editable source field channel {i} (hidden)',im,False))
    save_ora(out/'editable-project.ora',layers,merged)
    merged.convert('RGB').save(out/'frame-00.png')
    np.savez_compressed(out/'native-relief-fields.npz',height=height.astype(np.float32),mask=mask.astype(np.float32),components=np.array(components,dtype=np.float32))
    return {'height_min':float(height.min()),'height_max':float(height.max()),'relief_area_fraction':float(np.mean(mask>0)),
            'height_rms':float(np.sqrt(np.mean(height[mask>0]**2))),'layer_names':[v[0] for v in layers]}

def render_scale(out,F,seed):
    polys=[];co=F['coincidence'];pal=np.array([[210,80,55],[218,154,75],[223,219,184],[90,161,157]])
    quantities=[]
    # Twenty chronological windows, each with four scale laminae. Scaffold is fixed across inputs.
    for k in range(20):
        u=(k+.5)/20; angle=-2.9+u*5.6; rad=34+u*71
        origin=np.array([256+rad*np.cos(angle),264+rad*.78*np.sin(angle)])
        direction=np.array([np.cos(angle-.55),np.sin(angle-.55)])
        across=np.array([-direction[1],direction[0]])
        idx=np.arange(int(k*N/20),int((k+1)*N/20))
        for band in range(4):
            local=co[band,idx]; amp=float(np.sqrt(np.mean(local**2)))
            length=16+125*np.tanh(amp/1.6);halfwidth=1.6+12*np.tanh(amp/1.3)
            quantities.append([k,band,amp,length,halfwidth])
            channelenv=abs(F['bands'][band][:,idx]).mean(axis=1)
            balance=float((channelenv[0]-channelenv[2])/(channelenv.sum()+1e-12))
            s=np.linspace(0,1,44);positions=(k+s)/20
            modulation=.55+.45*np.tanh(interp_periodic(co[band],positions)/1.4)
            width=halfwidth*np.sin(np.pi*s)**.65*modulation
            spine=origin[None,:]+s[:,None]*length*direction[None,:]+across[None,:]*(band-1.5)*3
            spine+=across[None,:]*(length*(.13+.32*balance)*np.sin(np.pi*s))[:,None]
            # A folded, finely incised blade: transverse strips model curvature with explicit shaded facets.
            for n in range(len(s)-1):
                for rib in range(8):
                    a=-1+rib/4;b=-1+(rib+1)/4
                    xy=np.array([spine[n]+across*width[n]*a,spine[n]+across*width[n]*b,spine[n+1]+across*width[n+1]*b,spine[n+1]+across*width[n+1]*a])
                    fold=(a+b)/2
                    shine=.64+.27*np.sqrt(max(0,1-fold*fold))+.11*fold
                    ridge=.94 if (n%4==0) else 1.0
                    color=np.clip(pal[band]*shine*ridge+(1-abs(fold))**6*24,0,255)
                    depth=u+.016*band+.003*math.sin(s[n]*np.pi)
                    polys.append((depth,xy,color,f'time{k:02d}-band{band}'))
    evidence=polygon_art(out,polys,[22,37,47],80)
    evidence['laminae_time_band_amplitude_length_halfwidth']=quantities
    return evidence

def numeric(inputdir,report):
    records={};xs=[];features=[]
    for name in ['D01','D02']:
        p=Path(inputdir)/(name+'.json');d=json.loads(p.read_text());x=np.array(d['channels'],float)
        F=feature_set(x);xs.append(x);features.append(F)
        records[name]={'sha256':digest(p),'summary':summary(x,F)}
    periodic_errors=[]
    for x,F in zip(xs,features):
        errors=[]
        for i,(fc,tau) in enumerate(zip([3.25,4.25,5.5],[.11,.21,.38])):
            p=np.exp(-1/(FS*tau))*np.exp(2j*np.pi*fc/FS);q=F['resonators'][i]
            errors.append(float(np.max(abs(q-p*np.roll(q,1)-(1-abs(p))*np.tanh(x[i]/2.3)))))
        periodic_errors.append(errors)
    actual=np.sqrt(np.mean(abs(np.concatenate([F['bands'] for F in features],axis=-1))**2,axis=(1,2)))
    checks={'records':records,'frozen_band_scale':BAND_SCALE.tolist(),'development_pooled_band_rms':actual.tolist(),
            'max_fourier_magnitude_pair_error':float(np.max(abs(abs(np.fft.rfft(xs[0]))-abs(np.fft.rfft(xs[1]))))),
            'periodic_resonator_recurrence_max_errors':periodic_errors,
            'analytic_real_reconstruction_error':float(np.max(abs(features[0]['analytic'].real-np.fft.ifft(np.fft.fft(xs[0])*np.exp(-(abs(np.fft.fftfreq(N,1/FS))/12)**4)).real))),
            'feature_pair_relative_L2':{key:float(np.linalg.norm(features[0][key]-features[1][key])/(np.linalg.norm(features[0][key])+1e-15)) for key in ['cross','resonators','coincidence']},
            'not_artwork':True,'images_generated':0,'settings':SETTINGS}
    write_json(report,checks)
    print(json.dumps({k:v for k,v in checks.items() if k not in ['records','settings']},indent=2))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--job');ap.add_argument('--numeric',nargs=2);args=ap.parse_args()
    if args.numeric:
        numeric(*args.numeric);return
    if not args.job:ap.error('--job required')
    jobpath=Path(args.job).resolve();job=json.loads(jobpath.read_text())
    assert job['prototype']=='DS' and job['size']==512 and job['phases']==[0]
    assert job['variant'] in VARIANTS and isinstance(job['seed'],int)
    inp=Path(job['input_path']).resolve();assert digest(inp)==job['input_sha256']
    data=json.loads(inp.read_text());x=np.asarray(data['channels'],float)
    assert x.shape==(3,N) and np.all(np.isfinite(x)) and float(data['sample_rate_hz'])==FS
    out=Path(job.get('output_dir',jobpath.parent)).resolve();out.mkdir(parents=True,exist_ok=True)
    assert not (out/'frame-00.png').exists(), 'Refusing to replace an artwork attempt'
    F=feature_set(x)
    renderer={'phase_porcelain':render_phase,'memory_copper':render_memory,'scale_folio':render_scale}[job['variant']]
    visual_evidence=renderer(out,F,job['seed'])
    spec={'prototype':'DS','variant':job['variant'],'seed':job['seed'],'size':512,'phases':[0],
          'input_path':str(inp),'input_sha256':digest(inp),'dataset_id':data.get('dataset_id'),
          'settings':SETTINGS,'frozen_band_scale':BAND_SCALE.tolist(),'numeric_representation':summary(x,F),
          'geometry_evidence':visual_evidence,'software':{'numpy':np.__version__,'scipy':scipy.__version__,'pillow':PIL.__version__},
          'implementation_limits':['Painter sorting is approximate for crossing mesh facets.','Aesthetic mappings are lossy, noninvertible; images are not calibrated scientific charts.','A small reference review cannot establish worldwide originality.']}
    write_json(out/'scene-spec.json',spec)
    # Store the extracted representation for edit/reconstruction without requiring a fresh input fetch.
    np.savez_compressed(out/'representation.npz',**F)
    names=sorted(p.name for p in out.iterdir() if p.is_file() and p.name not in ['recipe.json',jobpath.name] and p.name in ['frame-00.png','editable-project.ora','editable-scene.svg','native-relief-fields.npz','scene-spec.json','representation.npz'])
    recipe={k:job.get(k) for k in ['prototype','seed','size','phases','variant','feedback_round','artist_critic_iteration','parent_piece','diagnostic_count']}
    recipe.update({'input_path':str(inp),'input_sha256':digest(inp),'dataset_id':data.get('dataset_id'),'job_sha256':digest(jobpath),'generator_sha256':digest(__file__),
                   'numeric_representation':summary(x,F),'outputs':[{'name':n,'sha256':digest(out/n)} for n in names]})
    write_json(out/'recipe.json',recipe)
    print(json.dumps({'status':'complete','variant':job['variant'],'outputs':names}))
if __name__=='__main__':main()
