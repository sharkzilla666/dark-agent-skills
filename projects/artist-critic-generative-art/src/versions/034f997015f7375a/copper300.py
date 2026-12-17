"""Copper field renderer v1: smooth distance families and periodic signal responses."""
import argparse,importlib.util,json,time
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image
spec=importlib.util.spec_from_file_location('dynamics',Path(__file__).with_name('dynamics_base.py'))
d=importlib.util.module_from_spec(spec);spec.loader.exec_module(d);o=d.o

def states(recipe):
    t=np.arange(512)/128.;u=t/4;hz=np.fft.fftfreq(512,1/128);inputs=[];responses=[];groups={}
    for ch in recipe['channels']:
        s=ch['signal'];group=s.get('source_group');phase=s.get('phase',0)
        f=round(s.get('frequency_hz',3)*4)/4;f2=round(s.get('secondary_hz',f+2)*4)/4
        mode=s.get('mode','packets');carrier=2*np.pi*f*t+phase
        if mode=='chirp':carrier=carrier+2*np.sin(2*np.pi*u+phase)
        x=1.6*(.75*np.sin(carrier)+.25*np.sin(2*np.pi*f2*t+2*phase))
        if mode=='beating':x=1.6*(.5*np.sin(carrier)+.5*np.sin(2*np.pi*f2*t+phase))
        if mode!='sustained' and s.get('pulses'):
            env=np.zeros(512)
            for mu,width,amp in s['pulses']:
                dist=(u-mu+.5)%1-.5;env+=amp*np.exp(-.5*(dist/width)**2)
            x*=env
        if group:
            if group in groups:x=groups[group].copy()
            else:groups[group]=x.copy()
        H=np.where(abs(hz)<=12,1,np.where(abs(hz)<16,.5*(1+np.cos(np.pi*(abs(hz)-12)/4)),0)).astype(complex)
        if s.get('lowpass_hz'):H*=np.exp(-(abs(hz)/s['lowpass_hz'])**4)
        if s.get('band_center_hz'):H*=np.exp(-.5*((abs(hz)-s['band_center_hz'])/s.get('band_sigma_hz',1.4))**2)
        H*=np.exp(-2j*np.pi*hz*4*s.get('delay_periods',0))
        x=np.fft.ifft(np.fft.fft(x)*H).real
        z=s.get('gain',.35)*d.oscillator(np.tanh(x/2.3),s.get('natural_hz',4),s.get('damping',.35))
        inputs.append(x);responses.append(z)
    return np.array(inputs),np.array(responses)

def render(job,out):
    started=time.monotonic();recipe=job['recipe'];N=2048;inputs,responses=states(recipe);spatial_responses=responses.astype(np.complex64);states_done=time.monotonic()
    assert np.isfinite(inputs).all() and np.isfinite(responses).all()
    weights=np.array([c.get('weight',1.) for c in recipe['channels']]);norm=np.sqrt(3*np.sum(weights**2))
    assert norm>0 and len(weights)<=8
    rgb=np.empty((N,N,3),np.uint8);ink_color=np.array([247,189,121],np.uint16)
    height_all=np.empty((N,N),np.float32);noise=np.random.default_rng(101).normal(0,.48,(1024,1024))
    light=o.unit(np.array([-.5,-.6,1.],np.float32));half=o.unit(np.array([-.25,-.3,1.8],np.float32))
    ax,ay,k,phase1,phase2=recipe.get('warp',[0,0,1,0,0]);assert abs(ax*ay*k*k)<1
    for start in range(0,N,128):
        end=min(N,start+128);lo=max(0,start-1);hi=min(N,end+1);yy,xx=np.mgrid[lo:hi,:N]
        X=(xx.astype(np.float32)-N/2)/(N*.35);Y=(yy.astype(np.float32)-N/2)/(N*.35)
        U=X+ax*np.sin(k*Y+phase1);V=Y+ay*np.sin(k*X+phase2);field=np.zeros_like(X)
        for i,ch in enumerate(recipe['channels']):
            dx=U-ch['center'][0];dy=V-ch['center'][1];phi=ch.get('rotation',0);a=float(np.sqrt(ch.get('aspect',1)));c=float(np.cos(phi));s=float(np.sin(phi))
            qx=(c*dx+s*dy)/a;qy=(-s*dx+c*dy)*a
            geom=ch.get('geometry','circle');eps=.015
            if geom=='superellipse':
                p=ch.get('p',3.2);e=.035;distance=((qx*qx+e*e)**(p/2)+(qy*qy+e*e)**(p/2))**(1/p)-2**(1/p)*e
            elif geom=='capsule':
                q=np.maximum(abs(qx)-ch.get('length',1)/2,0);distance=np.sqrt(q*q+qy*qy+eps*eps)-eps
            elif geom=='front':distance=qy+ch.get('curvature',.3)*qx*qx+ch.get('offset',1.5)
            else:distance=np.sqrt(qx*qx+qy*qy+eps*eps)-eps
            base_distance=distance.copy()
            if geom not in ['front','capsule'] and ch.get('angular_amplitude',0)!=0:
                amp=ch.get('angular_amplitude',0);order=ch.get('angular_order',3);assert int(order)==order
                distance+=amp*(1-np.exp(-(distance/.12)**2))*np.sin(order*np.arctan2(qy,qx)+ch.get('angular_phase',0))
            if geom=='front':u=distance/ch.get('L',1.6)+ch.get('readout_phase',0)
            else:
                distance=np.maximum(distance,0);u=(distance+ch.get('beta',0)*distance**2)/ch.get('L',1.6)+ch.get('readout_phase',0)
            sample=np.remainder(u,1)*512;index=sample.astype(np.int32);blend=sample-index.astype(np.float32)
            z=spatial_responses[i,index]*(1-blend)+spatial_responses[i,(index+1)&511]*blend
            e=ch.get('envelope',{});rr=abs(base_distance-ch.get('offset',1.5)) if geom=='front' else np.maximum(base_distance,0)
            if 'annulus_radius' in e:window=np.exp(-.5*((rr-e['annulus_radius'])/e.get('annulus_width',.25))**2)
            else:
                floor=e.get('floor',.12);window=floor+(1-floor)*np.exp(-.5*(rr/e.get('sigma',1.1))**4)
            field+=float(weights[i]/norm)*np.tanh(8*z.real+2*abs(z))*window
        height=.17*field;gy,gx=np.gradient(height,2/(N*.7));normal=o.unit(np.stack([-gx,-gy,np.ones_like(X)],axis=-1))
        lambert=np.clip(normal@light,0,1);shine=np.clip(normal@half,0,1)**38
        color=np.array([169,86,47],np.float32)*(.23+.91*lambert[...,None])+np.array([123,151,158],np.float32)*shine[...,None]*.65
        grain=map_coordinates(noise,[yy/2,xx/2],order=1,mode='nearest',prefilter=False)
        take=slice(start-lo,end-lo);base=np.clip(color+grain[...,None],0,255)[take].astype(np.uint8).astype(np.uint16)
        contour=np.exp(-((np.sin(height*93))/.10)**2);alpha=(contour*.27*255)[take].astype(np.uint8).astype(np.uint16)[...,None]
        rgb[start:end]=((base*(255-alpha)+ink_color*alpha+127)//255).astype(np.uint8)
        height_all[start:end]=height[take]
    field_done=time.monotonic();im=Image.fromarray(rgb);im.save(out/'art-2048.png',compress_level=1)
    im.resize((512,512),Image.Resampling.LANCZOS).save(out/'preview.png',compress_level=1)
    png_done=time.monotonic();np.savez(out/'native-fields.npz',height=height_all,input_channels=inputs,resonators=responses)
    o.write_json(out/'timings.json',{'states_seconds':states_done-started,'field_seconds':field_done-states_done,'png_seconds':png_done-field_done,'archive_seconds':time.monotonic()-png_done,'geometry_dtype':str(qx.dtype),'spatial_state_dtype':str(z.dtype),'signal_solver_dtype':str(responses.dtype)})
    assert np.isfinite(height_all).all() and (out/'art-2048.png').stat().st_size<50_000_000
    o.write_json(out/'render-info.json',{'resolution':[2048,2048],'native_not_upscaled':True,'height_bounds':[float(height_all.min()),float(height_all.max())],'warp_jacobian_lower_bound':1-abs(ax*ay*k*k),'angular_base_height':'absent','source_type':'synthetic periodic channels; exact input arrays and states archived','grain_seed':101,'readout':'periodic four-second signals at128Hz,512samples; carrier frequencies rounded to0.25Hz','height_formula':'0.17 weighted sum / sqrt(3 sum weights squared); no image normalization','native_fields':'native-fields.npz','bytes':(out/'art-2048.png').stat().st_size})

if __name__=='__main__':
    import time,gc
    ap=argparse.ArgumentParser();ap.add_argument('--job');ap.add_argument('--jobs-list');a=ap.parse_args()
    if a.jobs_list:
        manifest=json.loads(Path(a.jobs_list).read_text())
        for filename in manifest['jobs']:
            p=Path(filename);out=p.parent;job=json.loads(p.read_text())
            if (out/'receipt.json').exists():continue
            assert not (out/'art-2048.png').exists(),'Partial render requires inspection'
            started=time.monotonic();render(job,out)
            o.write_json(out/'receipt.json',{'status':'rendered','source_version':manifest['source_version'],'source_hashes':manifest['source_hashes'],'elapsed_seconds':time.monotonic()-started,'outputs':{v.name:o.digest(v) for v in out.iterdir() if v.suffix in ['.png','.npz','.json']}})
            print(json.dumps({'done':job['id'],'seconds':round(time.monotonic()-started,1)}),flush=True);gc.collect()
    else:
        p=Path(a.job);render(json.loads(p.read_text()),p.parent)
