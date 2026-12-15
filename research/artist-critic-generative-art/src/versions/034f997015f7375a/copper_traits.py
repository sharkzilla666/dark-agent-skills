"""Native4K copper trait experiments with2K antialiased companions; tiled field evaluation."""
import argparse,importlib.util,json
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image
spec=importlib.util.spec_from_file_location('square_base',Path(__file__).with_name('copper_square.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
o=s.o

def parameters(data,job):
    count=job['channels'];assert count in [1,3,6]
    F=s.c.features(data,count)
    F['resonators']*=job['response_gain']/.35
    centers=np.asarray(data['centers'][:count],float).copy()
    assert job['composition'] in ['centered','edge_led']
    if job['composition']=='edge_led':centers[0]=[-1.65,-.24]
    return F,centers

def render(F,centers,grid,seed,out=None):
    rgba=np.empty((grid,grid,4),np.uint8);rgba[...,3]=255
    ink=np.empty_like(rgba);ink[...,:3]=[247,189,121]
    heights=np.empty((grid,grid),np.float32) if out else None
    components=np.empty((len(centers),grid,grid),np.float32) if out else None
    noise=np.random.default_rng(seed).normal(0,.48,(1024,1024))
    env=np.mean(abs(F['analytic']),axis=0)
    light=o.unit(np.array([-.5,-.6,1.]));half=o.unit(np.array([-.25,-.3,1.8]))
    for start in range(0,grid,64):
        end=min(start+64,grid);lo=max(0,start-1);hi=min(grid,end+1)
        yy,xx=np.mgrid[lo:hi,:grid]
        X=(xx-grid/2)/(grid*.35);Y=(yy-grid/2)/(grid*.35)
        theta=np.arctan2(Y,X)
        field=np.zeros_like(X);parts=[]
        for i,(cx,cy) in enumerate(centers):
            r=np.hypot(X-cx,Y-cy);ang=np.arctan2(Y-cy,X-cx)
            u=np.maximum((r+.035*np.sin(ang*(i%3+2)))/1.6,0)
            state=o.interp_periodic(F['resonators'][i],u)
            part=np.tanh(8*state.real+2*abs(state))*s.extended_weight(r)
            parts.append(part);field+=part/np.sqrt(3*len(centers))
        height=.17*field
        gy,gx=np.gradient(height,2/(grid*.7))
        normals=o.unit(np.stack((-gx,-gy,np.ones_like(X)),axis=-1))
        lambert=np.clip(normals@light,0,1);specular=np.clip(normals@half,0,1)**38
        color=np.array([169,86,47])[None,None,:]*(.23+.91*lambert[...,None])+np.array([123,151,158])[None,None,:]*specular[...,None]*.65
        grain=noise[lo:hi] if grid==1024 else map_coordinates(noise,[yy*1024/grid,xx*1024/grid],order=1,mode='nearest',prefilter=False)
        color=np.clip(color+grain[...,None],0,255)
        take=slice(start-lo,end-lo)
        rgba[start:end,:,:3]=color[take].astype(np.uint8)
        contour=np.exp(-((np.sin(height*93))/.10)**2)
        ink[start:end,:,3]=(contour*.27*255).astype(np.uint8)[take]
        if out:
            heights[start:end]=height[take]
            for i,part in enumerate(parts):components[i,start:end]=part[take]
        if out and end%1024==0:print(json.dumps({'field_rows':end,'of':grid}),flush=True)
    relief=Image.fromarray(rgba);glints=Image.fromarray(ink)
    def compose(size):
        r=relief if size==grid else relief.resize((size,size),Image.Resampling.LANCZOS)
        g=glints if size==grid else glints.resize((size,size),Image.Resampling.LANCZOS)
        bg=o.base_image([16,27,31],size=size)
        merged=Image.alpha_composite(Image.alpha_composite(bg,r),g)
        return merged,[('Background',bg,True),('Copper relief',r,True),('Contour glints',g,True)]
    if out is None:return compose(512)[0].convert('RGB')
    native,_=compose(4096);native.convert('RGB').save(out/'art-4096.png')
    companion,layers=compose(2048);companion.convert('RGB').save(out/'art-2048.png')
    print('Both PNG exports saved.',flush=True)
    for i,component in enumerate(components):
        hidden=Image.fromarray(np.clip(127+100*component,0,255).astype(np.uint8)).resize((2048,2048),Image.Resampling.LANCZOS).convert('RGBA')
        layers.append((f'Source field channel {i} (hidden)',hidden,False))
    o.save_ora(out/'editable-project-2048.ora',layers,companion)
    assert np.isfinite(heights).all() and np.isfinite(components).all()
    np.savez_compressed(out/'native-relief-fields.npz',height=heights,components=components)
    return {'height_min':float(heights.min()),'height_max':float(heights.max()),'height_std':float(heights.std()),'native_grid':grid,'component_count':len(centers)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--job',required=True);args=ap.parse_args()
    jp=Path(args.job);job=json.loads(jp.read_text());out=jp.parent
    assert job['native_size']==4096 and job['companion_size']==2048
    assert not (out/'art-4096.png').exists()
    inp=Path(job['input_path']);assert o.digest(inp)==job['input_sha256']
    data=json.loads(inp.read_text());F,centers=parameters(data,job)
    if job.get('compatibility_reference'):
        ref=Path(job['compatibility_reference'])
        test=render(F,centers,1024,101)
        delta=np.abs(np.asarray(test).astype(int)-np.asarray(Image.open(ref).convert('RGB')).astype(int))
        o.write_json(out/'compatibility.json',{'maximum_channel_difference':int(delta.max()),'changed_values':int(np.count_nonzero(delta))})
        assert not delta.any(),'512px compatibility failed; do not render4K'
    evidence=render(F,centers,4096,101,out)
    np.savez_compressed(out/'representation.npz',resonators=F['resonators'],outline_analytic=F['analytic'],input_channels=np.asarray(data['channels'])[:job['channels']],centers=centers)
    exports={name:{'bytes':(out/name).stat().st_size,'sha256':o.digest(out/name)} for name in ['art-4096.png','art-2048.png']}
    assert exports['art-2048.png']['bytes']<job['file_size_limit_bytes']
    preferred='art-4096.png' if exports['art-4096.png']['bytes']<job['file_size_limit_bytes'] else 'art-2048.png'
    settings={'channels':job['channels'],'composition':job['composition'],'response_gain':job['response_gain'],'damping_ratio':.25,'centers':centers.tolist(),'natural_frequencies_hz':data['natural_frequencies_hz'][:job['channels']],'count_weight':float(1/np.sqrt(3*job['channels'])),'seed':101,'native_grid':4096,'native_export':'4096px directly sampled, not2x supersampled','companion_export':'2048px,2x supersampling','grain':'same original1024-grid seed realization, bilinear resampling','geometry':evidence,'exports':exports,'preferred_upload_file':preferred,'file_size_limit_bytes':job['file_size_limit_bytes'],'angular_base_height':'removed entirely; no replacement offset','trait_status':'comparison only; no new trait split','provenance':data.get('provenance',{'real_measurement_channels':0,'original_synthetic_channels_used':min(job['channels'],3),'additional_phase_variant_channels':max(0,job['channels']-3)})}
    o.write_json(out/'scene-spec.json',settings)
    o.write_json(out/'recipe.json',{'job':job,'sources':{p.name:o.digest(p) for p in Path(__file__).parent.glob('*.py')},'outputs':{p.name:o.digest(p) for p in out.iterdir() if p.suffix in ['.png','.ora','.npz']}})
    print(json.dumps({'status':'rendered','id':job['id'],'exports':exports,'preferred_upload_file':preferred}),flush=True)
if __name__=='__main__':main()
