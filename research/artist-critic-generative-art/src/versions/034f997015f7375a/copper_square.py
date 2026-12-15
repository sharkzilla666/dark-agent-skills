"""Two full-bleed square copper studies, preserving existing screen-space groove scale."""
import argparse,importlib.util,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter
spec=importlib.util.spec_from_file_location('channels_base',Path(__file__).with_name('copper_channels.py'))
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
o=c.o
interp_periodic=o.interp_periodic;unit=o.unit;base_image=o.base_image;save_ora=o.save_ora

def extended_weight(r):
    original=np.exp(-.5*(r/1.3)**4)
    join=np.exp(-.5);floor=.35
    rate=(2/1.3)*join/(join-floor)
    tail=floor+(join-floor)*np.exp(-rate*np.maximum(r-1.3,0))
    return np.where(r<=1.3,original,tail)

def checks(data):
    rr=np.linspace(0,3,4096);w=extended_weight(rr)
    assert np.isfinite(w).all() and w.min()>=.35 and w.max()<=1
    assert np.max(np.diff(w))<=1e-12
    inside=rr<=1.3
    assert np.array_equal(w[inside],np.exp(-.5*(rr[inside]/1.3)**4))
    eps=1e-6;left=(extended_weight(np.array(1.3))-extended_weight(np.array(1.3-eps)))/eps
    right=(extended_weight(np.array(1.3+eps))-extended_weight(np.array(1.3)))/eps
    assert abs(left-right)<1e-5
    for count in [3,6]:
        F=c.features(data,count);t=np.linspace(.1,.9,64)
        assert np.allclose(interp_periodic(F['resonators'],t),interp_periodic(F['resonators'],t+1))
    return {'inside_radius_1_3_envelope_unchanged':True,'tail_continuity_derivative_error':float(abs(left-right)),'envelope_floor':.35,'periodic_radial_readout_verified':True,'screen_space_scale_unchanged':True,'new_artwork_limit':2}

def render_square(out,F,seed,centers):
    size=1024
    yy,xx=np.mgrid[:size,:size]; X=(xx-size/2)/(size*.35); Y=(yy-size/2)/(size*.35)
    theta=np.arctan2(Y,X); radius=np.sqrt((X*.94)**2+(Y*1.08)**2)
    env=np.mean(abs(F['analytic']),axis=0)
    edge=1.02+.14*np.tanh(interp_periodic(env,(theta+np.pi)/(2*np.pi))/1.8)
    mask=np.ones_like(X)
    count=len(centers)
    field=np.zeros_like(X); components=[]
    for i,(cx,cy) in enumerate(centers):
        dx=X-cx;dy=Y-cy;r=np.hypot(dx,dy);ang=np.arctan2(dy,dx)
        # Continue the already periodic signal beyond one radial period without rescaling grooves.
        u=np.maximum((r+.035*np.sin(ang*(i%3+2)))/1.6,0)
        s=interp_periodic(F['resonators'][i],u)
        component=np.tanh(8*s.real+2*abs(s))*extended_weight(r)
        components.append(component);field+=component/np.sqrt(3*count)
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
    bg=base_image([16,27,31]);shadow=Image.new('RGBA',(512,512),(0,0,0,0))
    merged=bg.copy()
    for layer in [shadow,relief,lines]:merged=Image.alpha_composite(merged,layer)
    layers=[('Background',bg,True),('Unused object shadow (transparent)',shadow,False),('Resonant copper relief',relief,True),('Height contour glints',lines,True)]
    for i,c in enumerate(components):
        g=np.clip(127+100*c,0,255).astype(np.uint8);im=Image.fromarray(g,'L').resize((512,512),Image.Resampling.LANCZOS).convert('RGBA');layers.append((f'Editable source field channel {i} (hidden)',im,False))
    save_ora(out/'editable-project.ora',layers,merged)
    merged.convert('RGB').save(out/'frame-00.png')
    np.savez_compressed(out/'native-relief-fields.npz',height=height.astype(np.float32),mask=mask.astype(np.float32),components=np.array(components,dtype=np.float32))
    return {'height_min':float(height.min()),'height_max':float(height.max()),'relief_area_fraction':float(np.mean(mask>0)),
            'height_rms':float(np.sqrt(np.mean(height[mask>0]**2))),'layer_names':[v[0] for v in layers]}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--job');ap.add_argument('--check');ap.add_argument('--input');a=ap.parse_args()
    if a.check:o.write_json(a.check,checks(json.loads(Path(a.input).read_text())));return
    jobpath=Path(a.job);job=json.loads(jobpath.read_text());out=jobpath.parent
    assert job['channels'] in [3,6] and job['size']==512 and not (out/'frame-00.png').exists()
    inp=Path(job['input_path']);assert o.digest(inp)==job['input_sha256']
    data=json.loads(inp.read_text());count=job['channels'];F=c.features(data,count)
    with np.load(Path(job['reference_directory'])/'representation.npz') as ref:
        assert np.array_equal(F['resonators'],ref['resonators'])
    evidence=render_square(out,F,101,data['centers'][:count])
    np.savez_compressed(out/'representation.npz',resonators=F['resonators'],outline_analytic=F['analytic'],input_channels=np.asarray(data['channels'])[:count],centers=np.asarray(data['centers'])[:count])
    with np.load(out/'native-relief-fields.npz') as z:
        assert np.all(z['mask']==1) and np.isfinite(z['height']).all()
        h=z['height'];evidence['corner_height_std']=[float(a.std()) for a in [h[:128,:128],h[:128,-128:],h[-128:,:128],h[-128:,-128:]]]
    settings={'channels':count,'damping_ratio':.25,'natural_frequencies_hz':data['natural_frequencies_hz'][:count],'centers':data['centers'][:count],'sum_weight':float(1/np.sqrt(3*count)),'seed':101,'field_extension':{'boundary':'opaque full square; no object perimeter or contact shadow','radial_time':'same r/1.6 time scale; periodic continuation instead of upper clamp','radial_envelope':'original through r1.3; C1-matched exponential tail toward0.35 thereafter','sampling':'same1024 grid ->512 output; no crop or zoom','unchanged':'same input bank, states, center locations, angular readout, gain, copper lighting and contour spacing'},'geometry':evidence,'limits':['Outer field behavior changes in addition to removing the mask.','Periodic continuation can reveal repeated radial motifs.','No claim of seamless tiling across opposite image edges.','512px studies only; no per-image contrast tuning.']}
    o.write_json(out/'scene-spec.json',settings)
    o.write_json(out/'recipe.json',{'job':job,'sources':{p.name:o.digest(p) for p in Path(__file__).parent.glob('*.py')},'outputs':{p.name:o.digest(p) for p in out.iterdir() if p.suffix in ['.png','.ora','.npz']}})
    print(json.dumps({'status':'rendered','channels':count,'geometry':evidence}),flush=True)
if __name__=='__main__':main()
