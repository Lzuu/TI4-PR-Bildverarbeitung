"""Reproducible comic outfit previews and warm rendering costs, no webcam/GUI."""
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import cv2
import numpy as np
import config
import outfits
import lightsaber
from suit_rig import SuitRenderer
from tools.preview_suit import scene,label,measure


def main():
    out=ROOT.parent/'docs/chef-outfit-worlds'
    out.mkdir(parents=True,exist_ok=True)
    cv2.setNumThreads(1)
    rows=[]
    renderers={k:outfits.OutfitRenderer() for k in ('knight','chef')}
    for kind in ('knight','chef'):
        frames=[]
        for i,angle in enumerate((-25,0,35)):
            raw,mask,pose,face,keep=scene('side',scale=.9,shift=(0,90))
            # Keep the real portrait; offset the tracked tip for different swings.
            world=outfits.world_image(kind,raw.shape[1],raw.shape[0])
            frame=np.where(mask[:,:,None]>0,raw,world)
            grip=np.asarray(lightsaber.pose_grips(pose)['r'],np.float32)
            direction=np.array((np.sin(np.radians(angle)),-np.cos(np.radians(angle))))
            saber=lightsaber.Saber(tuple(np.rint(grip+direction*230).astype(int)),
                                   tuple(np.rint(grip+direction*22).astype(int)),
                                   tuple(np.rint(grip-direction*22).astype(int)))
            renderers[kind].draw_head(frame,raw,kind,face,pose,now=i/30,source=0,keep=keep)
            lightsaber.draw_saber(frame,saber,artwork=lambda dst,s:renderers[kind].draw_weapon(dst,s,kind))
            frames.append(label(cv2.resize(frame,(480,360)),outfits.CATALOG[kind].label+f' / swing {angle}'))
        rows.append(np.hstack(frames))
    cv2.imwrite(str(out/'outfits.png'),np.vstack(rows))
    raw,mask,pose,face,keep=scene('down',scale=.8,shift=(0,90))
    panel=np.where(mask[:,:,None]>0,raw,outfits.world_image('chef',raw.shape[1],raw.shape[0]))
    outfits.OutfitRenderer().draw_head(panel,raw,'chef',face,pose,now=1,source=0)
    import main                     # the menu layout lives there (#158)
    ph,pw=panel.shape[:2]
    outfits.draw_choices(panel,main.outfit_targets(pw,ph),main.extras_target(pw,ph),'chef',
                         active=2,progress=.65)
    cv2.imwrite(str(out/'selection.png'),panel)
    cv2.imwrite(str(out/'worlds.png'),np.hstack([label(outfits.world_image(k,480,270).copy(),k)
                                               for k in ('chef','knight','astronaut')]))
    timings=[]
    for kind in ('knight','chef'):
        renderer=outfits.OutfitRenderer()
        saber=lightsaber.Saber((690,150),(690,390),(690,430))
        def draw():
            frame=raw.copy()
            renderer.draw_head(frame,raw,kind,face,pose,now=time.monotonic(),source=0)
            renderer.draw_weapon(frame,saber,kind)
        timings.append(measure(kind,draw,100))
    (out/'measurements.json').write_text(json.dumps(dict(opencv=cv2.__version__,threads=1,
        scene=[960,720],timings=timings,limits='Synthetic geometry / warm render only, not live FPS.'),indent=2),encoding='utf-8')
    print(json.dumps(timings,indent=2))


if __name__=='__main__':
    main()
