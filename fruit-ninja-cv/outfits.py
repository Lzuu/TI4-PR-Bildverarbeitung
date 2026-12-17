"""Local comic headwear/weapon pairs; camera face and existing input stay real."""
from dataclasses import dataclass
from functools import lru_cache
import json
import logging
from pathlib import Path

import cv2
import numpy as np

import config
from suit_rig import Sprite, SuitRenderer, alpha_over, segment_transform, load_assets, _premultiplied_float
from utils import draw_text, imread

logger = logging.getLogger(__name__)
ASSET_DIR = Path(__file__).resolve().parent/'outfit_assets'


@dataclass(frozen=True)
class Outfit:
    label: str
    head: str = None
    weapon: str = None
    color: tuple = (255,220,80)


CATALOG = {
    'astronaut': Outfit('Astronaut',color=(255,220,80)),
    'knight': Outfit('Ritter','knight-helmet','knight-sword',(60,210,255)),
    'chef': Outfit('Koch','chef-hat','chef-spoon',(70,165,240)),
    'none': Outfit('Ohne Outfit',color=(220,220,220)),
}


def normalize(value):
    return value if isinstance(value,str) and value in CATALOG else 'astronaut'


@lru_cache(maxsize=4)
def load_asset(name):
    try:
        image = imread(ASSET_DIR/(name+'.png'),cv2.IMREAD_UNCHANGED)
        if image is None or image.ndim != 3 or image.shape[2] != 4:
            raise ValueError('Missing RGBA outfit asset')
        factor = min(1.,512/max(image.shape[:2]))
        if factor < 1:
            premult = cv2.resize(_premultiplied_float(image),None,fx=factor,fy=factor,interpolation=cv2.INTER_AREA)
            alpha = premult[:,:,3:4]
            color = np.divide(premult[:,:,:3],alpha,out=np.zeros_like(premult[:,:,:3]),where=alpha>1e-6)
            image = np.rint(np.clip(np.concatenate((color,alpha*255),axis=2),0,255)).astype(np.uint8)
        return Sprite.prepare(image)
    except (OSError,ValueError,cv2.error):
        logger.warning('Outfit asset unavailable: %s',name,exc_info=True)
        return None


@lru_cache(maxsize=4)
def asset_meta(name):
    try:
        data = json.loads((ASSET_DIR/'anchors.json').read_text(encoding='utf-8'))[name]
    except (OSError,ValueError,KeyError,TypeError):
        logger.warning('Outfit anchors unavailable: %s',name,exc_info=True)
        return None
    sprite = load_asset(name)
    if sprite is None:
        return None
    h,w = sprite.image.shape[:2]
    return {key:np.asarray(value,np.float32)*(w,h) if key in ('tip','grip','opening_center')
            else np.asarray(value,np.float32)*(w,h) if key == 'opening_size'
            else float(value)*w if key == 'reference_width' else value
            for key,value in data.items()}


def weapon_matrices(saber, meta):
    """The generated grip centre is pinned to the tracked palm; tip is the pen."""
    tip, emitter, pommel = np.asarray(saber,np.float32)
    grip = (emitter+pommel)/2
    anchors = np.float32([meta['tip'],meta['grip']])
    targets = np.float32([tip,grip])
    thickness = max(6.,min(24.*config.SCALE,float(np.linalg.norm(pommel-emitter))*.45))
    matrix = segment_transform(anchors,*targets,thickness,meta['reference_width'])
    return [(matrix,anchors,targets)]


class OutfitRenderer:
    def __init__(self):
        self.tracker = None
        self.source = None
        self.missing = False
        self.frame_time = None

    def reset(self):
        if self.tracker is not None:
            self.tracker.reset()
        self.source = None
        self.missing = False
        self.frame_time = None

    def draw_head(self,frame,original,kind,face,pose,*,now,source,keep=None):
        spec = CATALOG[normalize(kind)]
        if spec.head is None:
            return
        if self.tracker is None:
            self.tracker = SuitRenderer()  # reuse the tested calibrated head filter
        key = (kind,source,frame.shape)
        if key != self.source:
            self.tracker.reset()
            self.source = key
            self.frame_time = None
        dt = 1/30 if self.frame_time is None else max(0.,now-self.frame_time)
        self.frame_time = now
        hold = max(.12,min(.4,dt*max(1,config.FACE_DETECT_EVERY)+.025))
        head = self.tracker._head(face,pose,now,hold_seconds=hold)
        sprite = load_asset(spec.head)
        if sprite is None:
            self.missing = True
            return
        if head is None:
            return
        (x,y,w,h),angle = head
        meta = asset_meta(spec.head)
        if meta is None:
            self.missing = True
            return
        if kind == 'knight':
            center = meta['opening_center']
            sx,sy = w*1.12/meta['opening_size'][0],h*1.10/meta['opening_size'][1]
            target = np.array((x+w/2,y+h*.51))
            # Original camera pixels under the aperture, never a stored face image.
            mask = np.zeros(frame.shape[:2],np.uint8)
            cv2.ellipse(mask,(round(x+w/2),round(y+h*.5)),
                        (max(1,round(w*.55)),max(1,round(h*.55))),angle,0,360,255,-1)
            cv2.copyTo(original,mask,frame)
        else:
            # Toque headband sits just above the forehead; the face is not painted.
            center = np.array((sprite.image.shape[1]/2,sprite.image.shape[0]*.96))
            sx = w*1.65/(sprite.bounds[2])
            sy = sx
            target = np.array((x+w/2,y+h*.10))
        radians = np.radians(angle)
        rotation = np.float32([[np.cos(radians),-np.sin(radians)],[np.sin(radians),np.cos(radians)]])
        linear = rotation@np.diag((sx,sy))
        matrix = np.column_stack((linear,target-linear@center)).astype(np.float32)
        alpha_over(frame,sprite,matrix)
        if keep is not None:
            cv2.copyTo(original,keep,frame)

    def draw_weapon(self,frame,saber,kind):
        spec = CATALOG[normalize(kind)]
        if spec.weapon is None or saber is None:
            return False
        sprite = load_asset(spec.weapon)
        meta = asset_meta(spec.weapon)
        if sprite is None or meta is None:
            self.missing = True
            cv2.line(frame,tuple(map(round,saber.tip)),tuple(map(round,saber.hilt_bottom)),
                     spec.color,max(2,round(6*config.SCALE)),cv2.LINE_AA)
            return True
        for matrix,_,_ in weapon_matrices(saber,meta):
            alpha_over(frame,sprite,matrix)
        return True


def button(w,h):
    s=config.SCALE
    return (w-round(280*s),h-round(186*s),round(260*s),round(48*s))


def targets(w,h):
    r=round(min(w*.085,h*.13))
    return [(round(w*x),round(h*.64),r) for x in (.14,.38,.62,.86)]+[(w//2,round(h*.88),round(28*config.SCALE))]


def draw_button(frame,kind):
    h,w=frame.shape[:2];x,y,bw,bh=button(w,h)
    cv2.rectangle(frame,(x,y),(x+bw,y+bh),(45,38,33),-1)
    cv2.rectangle(frame,(x,y),(x+bw,y+bh),CATALOG[kind].color,2)
    draw_text(frame,'Outfit: '+CATALOG[kind].label,(x+12*config.SCALE,y+31*config.SCALE),scale=.6)


def draw_panel(frame,kind,active=None,progress=0):
    h,w=frame.shape[:2]
    # Keep the upper live preview visible; cards occupy the lower half.
    y0=round(h*.40)
    roi=frame[y0:];roi[:]=(roi.astype(np.float32)*.25).astype(np.uint8)
    draw_text(frame,'Outfit waehlen: Stift halten oder klicken',(w//2,round(h*.46)),scale=.7,center=True)
    for i,((key,spec),(x,y,r)) in enumerate(zip(CATALOG.items(),targets(w,h))):
        selected=key==kind
        cv2.circle(frame,(x,y),r,(45,40,35),-1,cv2.LINE_AA)
        cv2.circle(frame,(x,y),r,spec.color if selected else (130,130,130),3,cv2.LINE_AA)
        sprite=load_asset(spec.head) if spec.head else None
        if key=='astronaut':
            sprite=load_assets()[0]['helmet']
        if sprite is not None:
            sh,sw=sprite.image.shape[:2];factor=r*1.6/max(sh,sw)
            matrix=np.float32([[factor,0,x-sw*factor/2],[0,factor,y-sh*factor/2]])
            alpha_over(frame,sprite,matrix)
        else:
            draw_text(frame,'A' if key=='astronaut' else '-',(x,y+10),scale=1,center=True)
        draw_text(frame,spec.label,(x,y+r+22*config.SCALE),scale=.58,color=spec.color,center=True)
        weapon_label={'astronaut':'Lichtschwert','knight':'Schwert','chef':'Kochloeffel','none':'Stift'}[key]
        draw_text(frame,weapon_label,(x,y+r+43*config.SCALE),scale=.43,color=(200,200,200),center=True)
        if active==i:
            cv2.ellipse(frame,(x,y),(r+5,r+5),-90,0,360*progress,(255,255,255),3,cv2.LINE_AA)
    x,y,r=targets(w,h)[-1]
    cv2.circle(frame,(x,y),r,(65,85,65),-1,cv2.LINE_AA)
    draw_text(frame,'OK',(x,y+7*config.SCALE),scale=.55,center=True)
    if active==4:
        cv2.ellipse(frame,(x,y),(r+4,r+4),-90,0,360*progress,(255,255,255),3,cv2.LINE_AA)
