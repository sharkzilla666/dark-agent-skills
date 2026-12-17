"""Nested channel-count comparison. Original material; fixed outline; no data fitting."""
import argparse, importlib.util, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
spec=importlib.util.spec_from_file_location('dynamics_base',Path(__file__).with_name('dynamics_base.py'))
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d)
o=d.o
interp_periodic=o.interp_periodic;unit=o.unit;base_image=o.base_image;save_ora=o.save_ora

def features(data,count):
    outline=np.asarray(data['outline_channels'],float)
    x=np.asarray(data['channels'],float)[:count]
    F=o.feature_set(outline)
    F['resonators']=.35*np.array([d.oscillator(np.tanh(row/2.3),f,.25) for row,f in zip(x,data['natural_frequencies_hz'][:count])])
    return F

def checks(data):
    x=np.asarray(data['channels']);original=np.asarray(data['outline_channels'])
    assert x.shape==(12,512) and np.array_equal(x[:3],original)
    errors=[]
    for i in range(3,12):
        err=float(np.max(abs(abs(np.fft.rfft(x[i]))-abs(np.fft.rfft(original[i%3])))))
        assert err<1e-10;errors.append(err)
    F=features(data,3)
    ref,_=d.features(original,'under')
    assert np.array_equal(F['resonators'],ref['resonators'])
    correlations=np.corrcoef(x)
    assert np.isfinite(correlations).all()
    return {'original_channels_unchanged':True,'extra_channel_magnitude_errors':errors,'three_channel_states_exact':True,'correlation_matrix':correlations.tolist(),'counts':[1,3,6,12],'weight_rule':'1/sqrt(3*C); covariance not normalized away'}

def render_channels(out,F,seed,centers):
    size=1024
    yy,xx=np.mgrid[:size,:size]; X=(xx-size/2)/(size*.35); Y=(yy-size/2)/(size*.35)
    theta=np.arctan2(Y,X); radius=np.sqrt((X*.94)**2+(Y*1.08)**2)
    env=np.mean(abs(F['analytic']),axis=0)
    edge=1.02+.14*np.tanh(interp_periodic(env,(theta+np.pi)/(2*np.pi))/1.8)
    mask=np.clip((edge-radius)*size*.35,0,1)
    count=len(centers)
    field=np.zeros_like(X); components=[]
    for i,(cx,cy) in enumerate(centers):
        dx=X-cx;dy=Y-cy;r=np.hypot(dx,dy);ang=np.arctan2(dy,dx)
        # Radial time 0..4 sec; angular perturbation is fixed and sub-window scale.
        u=np.clip((r+.035*np.sin(ang*(i%3+2)))/1.6,0,.999999)
        s=interp_periodic(F['resonators'][i],u)
        component=np.tanh(8*s.real+2*abs(s))*np.exp(-.5*(r/1.3)**4)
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
    ap=argparse.ArgumentParser();ap.add_argument('--job');ap.add_argument('--check');ap.add_argument('--input');a=ap.parse_args()
    if a.check:o.write_json(a.check,checks(json.loads(Path(a.input).read_text())));return
    path=Path(a.job);job=json.loads(path.read_text());out=path.parent
    assert job['size']==512 and job['channels'] in [1,3,6,12]
    assert not (out/'frame-00.png').exists()
    inp=Path(job['input_path']);assert o.digest(inp)==job['input_sha256']
    data=json.loads(inp.read_text());count=job['channels'];F=features(data,count)
    evidence=render_channels(out,F,101,data['centers'][:count])
    np.savez_compressed(out/'representation.npz',resonators=F['resonators'],outline_analytic=F['analytic'],input_channels=np.asarray(data['channels'])[:count],centers=np.asarray(data['centers'])[:count])
    with np.load(out/'native-relief-fields.npz') as z:
        h=z['height'];inside=z['mask']>.5;gy,gx=np.gradient(h)
        evidence['height_std_inside']=float(h[inside].std())
        evidence['rms_pixel_gradient_inside']=float(np.sqrt(np.mean((gx*gx+gy*gy)[inside])))
        evidence['mask_area_pixels']=float(z['mask'].sum())
    settings={'channels':count,'damping_ratio':.25,'natural_frequencies_hz':data['natural_frequencies_hz'][:count],'centers':data['centers'][:count],'sum_weight':float(1/np.sqrt(3*count)),'oscillator_gain':.35,'outline':'Fixed original3-channel V01 analytic envelope for all counts','input_method':data['extra_channel_method'],'phase_seed':data['phase_seed'],'placement_seed':data['placement_seed'],'geometry':evidence,'limits':['Added channels are synthetic and have new phases and spatial centers.','Height-variance scaling is approximate; no per-image RMS/contrast normalization.','Spatial gradient is not a perceptual quality or novelty score.']}
    o.write_json(out/'scene-spec.json',settings)
    o.write_json(out/'recipe.json',{'job':job,'sources':{p.name:o.digest(p) for p in Path(__file__).parent.glob('*.py')},'outputs':{p.name:o.digest(p) for p in out.iterdir() if p.suffix in ['.png','.ora','.npz']}})
    print(json.dumps({'status':'rendered','channels':count,'geometry':evidence}),flush=True)
if __name__=='__main__':main()
