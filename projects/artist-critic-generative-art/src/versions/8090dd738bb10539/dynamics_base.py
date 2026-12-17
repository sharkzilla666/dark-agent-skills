"""Copper dynamics: four bounded previews; exact periodic ZOH second-order states."""
import argparse, importlib.util, json
from pathlib import Path
import numpy as np
import scipy
from scipy import signal, ndimage
from PIL import Image, ImageFilter
spec=importlib.util.spec_from_file_location('original',Path(__file__).with_name('signature_r01.py'))
o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
interp_periodic=o.interp_periodic;unit=o.unit;base_image=o.base_image;save_ora=o.save_ora
FS=128.;N=512
FREQUENCIES=[3.25,4.25,5.5]
DAMPING=[.25,1.,2.]
GAIN=.35

def matrices(f,zeta):
    w=2*np.pi*f
    A=np.array([[0.,w],[-w,-2*zeta*w]])
    B=np.array([[0.],[w]])
    Ad,Bd,_,_,_=signal.cont2discrete((A,B,np.eye(2),np.zeros((2,1))),1/FS,method='zoh')
    return Ad,Bd

def oscillator(u,f,zeta):
    Ad,Bd=matrices(f,zeta)
    z=np.exp(2j*np.pi*np.fft.fftfreq(len(u)))
    rhs=np.fft.fft(u)[:,None]*Bd[:,0][None,:]
    state_fft=np.linalg.solve(z[:,None,None]*np.eye(2)-Ad,rhs[...,None])[...,0]
    complex_states=np.fft.ifft(state_fft,axis=0)
    assert np.max(abs(complex_states.imag))<1e-10
    states=complex_states.real
    residual=np.roll(states,-1,axis=0)-states@Ad.T-u[:,None]*Bd[:,0]
    assert np.max(abs(residual))<1e-10
    return states[:,0]+1j*states[:,1]

def lowpass(u,cutoff):
    taps=signal.firwin(129,cutoff,fs=FS,window='hamming')
    h=np.roll(np.pad(taps,(0,N-len(taps))),-64)
    return np.fft.ifft(np.fft.fft(u,axis=-1)*np.fft.fft(h),axis=-1).real

def features(x,variant):
    F=o.feature_set(x);u=np.tanh(x/2.3)
    if variant!='state_regions':
        damping={'under':.25,'critical':1.,'over':2.}[variant]
        F['resonators']=GAIN*np.array([oscillator(row,f,damping) for row,f in zip(u,FREQUENCIES)])
        return F,None
    sos=signal.cheby1(2,.5,[1.5,12.],btype='bandpass',fs=FS,output='sos')
    e=np.exp(-2j*np.pi*np.fft.fftfreq(N));H=np.ones(N,complex)
    for b0,b1,b2,a0,a1,a2 in sos:H*=(b0+b1*e+b2*e**2)/(a0+a1*e+a2*e**2)
    band=np.fft.ifft(np.fft.fft(u,axis=-1)*H,axis=-1).real
    envelope=ndimage.gaussian_filter1d(abs(signal.hilbert(band,axis=-1)),.06*FS,axis=-1,mode='wrap')
    derivative=(np.roll(envelope,-1,axis=-1)-np.roll(envelope,1,axis=-1))*FS/2
    attack=np.tanh(abs(derivative)*.12/.25)
    activity=np.tanh(envelope/.35)
    weights=np.stack([attack,(1-attack)*activity,(1-attack)*(1-activity)])
    bank=np.array([[oscillator(row,f,zeta) for row,f in zip(band,FREQUENCIES)] for zeta in DAMPING])
    F['resonators']=GAIN*np.sum(weights*bank,axis=0)
    region={'trend':lowpass(u,1.5),'fast':u-lowpass(u,8.),'band':band,'envelope':envelope,'attack':attack,'weights':weights,'oscillator_bank':bank,'sos':sos}
    assert np.allclose(weights.sum(axis=0),1) and weights.min()>=0
    return F,region

def numeric_checks():
    checks=[]
    for f in FREQUENCIES:
        for zeta in DAMPING:
            Ad,Bd=matrices(f,zeta);poles=np.linalg.eigvals(Ad)
            assert np.max(abs(poles))<1
            state=np.array([1.,0.]);q=[]
            for _ in range(1024):q.append(state[0]);state=Ad@state
            q=np.array(q);crossings=int(np.sum(q[:-1]*q[1:]<0))
            assert crossings>0 if zeta<1 else crossings==0
            if zeta>=1:assert np.max(np.diff(q))<1e-12
            const=oscillator(np.ones(N),f,zeta)
            assert np.max(abs(const.real-1))<1e-10 and np.max(abs(const.imag))<1e-10
            checks.append({'frequency':f,'damping':zeta,'max_pole_radius':float(max(abs(poles))),'free_decay_zero_crossings':crossings,'dc_gain_error':float(np.max(abs(const-1)))})
    sample=np.sin(2*np.pi*np.arange(N)/N*7)[None,:]*np.array([[1.],[.5],[-.2]])
    for scale in [0.,.01,1.,10.]:
        for variant in ['under','critical','over','state_regions']:
            F,R=features(sample*scale,variant)
            assert np.isfinite(F['resonators']).all()
            if scale==0:assert np.max(abs(F['resonators']))==0
            if R is not None:
                assert all(np.isfinite(v).all() for v in R.values())
                u=np.tanh(sample*scale/2.3)
                assert np.allclose(R['fast']+lowpass(u,8.),u)
    return {'oscillators':checks,'finite_at_test_gains':[0,.01,1,10],'zero_input_response_zero':True,'fir_complement_exact':True,'not_a_domain_coverage_claim':True}

def render_relief(out,F,seed,region=None):
    size=1024
    yy,xx=np.mgrid[:size,:size]; X=(xx-size/2)/(size*.35); Y=(yy-size/2)/(size*.35)
    theta=np.arctan2(Y,X); radius=np.sqrt((X*.94)**2+(Y*1.08)**2)
    env=np.mean(abs(F['analytic']),axis=0)
    edge=1.02+.14*np.tanh(interp_periodic(env,(theta+np.pi)/(2*np.pi))/1.8)
    if region is not None:
        t=(theta+np.pi)/(2*np.pi)
        edge=.94+.22*np.tanh(interp_periodic(region["envelope"].mean(axis=0),t)/.25)+.12*np.tanh(interp_periodic(abs(F["resonators"]).mean(axis=0),t)/.12)
    mask=np.clip((edge-radius)*size*.35,0,1)
    centers=[(-.36,-.24),(.34,-.12),(.03,.43)]
    field=np.zeros_like(X); components=[]; accents=np.zeros_like(X)
    for i,(cx,cy) in enumerate(centers):
        dx=X-cx;dy=Y-cy;r=np.hypot(dx,dy);ang=np.arctan2(dy,dx)
        # Radial time 0..4 sec; angular perturbation is fixed and sub-window scale.
        u=np.clip((r+.035*np.sin(ang*(i+2)))/1.6,0,.999999)
        s=interp_periodic(F['resonators'][i],u)
        component=np.tanh(8*s.real+2*abs(s))*np.exp(-.5*(r/1.3)**4)
        if region is not None:
            local=interp_periodic(region["attack"][i],u)
            window=np.exp(-.5*(r/1.3)**4)
            component += (.15*np.tanh(interp_periodic(region["trend"][i],u)/.2)+.12*local*np.tanh(interp_periodic(region["fast"][i],u)/.3))*window
            accents += local*window/3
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
    if region is not None:inkalpha*=.2+.8*accents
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

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--job');ap.add_argument('--check');a=ap.parse_args()
    if a.check:o.write_json(a.check,numeric_checks());return
    path=Path(a.job);job=json.loads(path.read_text());out=path.parent
    assert job['size']==512 and job['variant'] in ['under','critical','over','state_regions']
    assert not (out/'frame-00.png').exists()
    inp=Path(job['input_path']);assert o.digest(inp)==job['input_sha256']
    data=json.loads(inp.read_text());x=np.asarray(data['channels'],float)
    assert x.shape==(3,N) and data['sample_rate_hz']==FS and np.isfinite(x).all()
    F,R=features(x,job['variant'])
    evidence=render_relief(out,F,job['seed'],R)
    np.savez_compressed(out/'representation.npz',**F)
    if R is not None:np.savez_compressed(out/'state-features.npz',**R)
    with np.load(out/'native-relief-fields.npz') as fields:
        mask=fields['mask'];height=fields['height']
        evidence['mask_area_pixels']=float(mask.sum())
        evidence['height_std_inside']=float(height[mask>.5].std())
        evidence['surface_compression_fraction']=float(np.mean(abs(np.tanh(8*F['resonators'].real+2*abs(F['resonators'])))>.99))
    settings={'equation':'q_ddot + 2*zeta*omega*q_dot + omega^2*q = omega^2*u','state':'[displacement, velocity/omega] sampled at start of each input interval','discretization':'exact zero-order hold; periodic steady state by DFT resolvent','input_compression':'tanh(x/2.3)','natural_frequencies_hz':FREQUENCIES,'damping_ratios':DAMPING,'common_output_gain':GAIN,'period_seconds':4,'render':'Original copper material, fixed light, seed101, 1024 internal grid to512 output; no per-image normalization','region_extension':{'filter':'Chebyshev I N=2 bandpass (four poles), 0.5dB ripple, 1.5..12Hz, periodic causal frequency response','fir':'129-tap Hamming lowpass at1.5Hz for broad form and8Hz with complementary residual for fine detail; centered circular convolution cancels64-sample delay, offline/noncausal','envelope':'Hilbert magnitude of bandpass output; periodic Gaussian sigma0.06 seconds','attack':'tanh(abs(centered envelope derivative)*0.12/0.25), includes falling edges','activity':'tanh(envelope/0.35)','weights':'[attack,(1-attack)*activity,(1-attack)*(1-activity)] over zeta=[.25,1,2]','meaning':'Blends outputs of fixed oscillator bank; not a single oscillator with time-varying physical damping','outline':'radius .94 + .22*tanh(mean envelope/.25) + .12*tanh(mean abs blended state/.12), angular readout','local_detail':'Radial readout of FIR trend and event-weighted highpass residual; event-weighted contour glints'},'geometry':evidence,'numpy':np.__version__,'scipy':scipy.__version__}
    o.write_json(out/'scene-spec.json',settings)
    o.write_json(out/'recipe.json',{'job':job,'source_sha256':o.digest(__file__),'original_source_sha256':o.digest(Path(__file__).with_name('signature_r01.py')),'outputs':{p.name:o.digest(p) for p in out.iterdir() if p.suffix in ['.png','.ora','.npz']}})
    print(json.dumps({'status':'rendered','variant':job['variant'],'geometry':evidence}),flush=True)
if __name__=='__main__':main()
