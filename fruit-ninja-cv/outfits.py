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
    'knight': Outfit('Ritter','knight-helmet-visor','knight-sword',(60,210,255)),
    'chef': Outfit('Koch','chef-hat-balanced','chef-knife',(70,165,240)),
    'none': Outfit('Ohne Outfit',color=(220,220,220)),
}


def normalize(value):
    return value if isinstance(value,str) and value in CATALOG else 'astronaut'


@lru_cache(maxsize=8)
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


@lru_cache(maxsize=8)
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
    return {key:np.asarray(value,np.float32)*(w,h)
            if key in ('tip','grip','opening_center','band_anchor','opening_size','eye_center','eye_size','fit_size')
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

    def draw_head(self,frame,original,kind,face,pose,*,now,source,keep=None,extras=True):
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
        head = self.tracker._head(face,pose,now,hold_seconds=hold,keep=keep)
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
        radians = np.radians(angle)
        rotation = np.float32([[np.cos(radians),-np.sin(radians)],[np.sin(radians),np.cos(radians)]])
        if kind == 'knight':
            center = meta['eye_center']
            # Shell size follows the face; the narrow slit only defines its anchor.
            sx,sy = w/meta['fit_size'][0],h/meta['fit_size'][1]
            target = np.array((x+w/2,y+h*.51))+rotation@np.array((0,-h*.13))
            if pose is not None and all(pose.valid(i) for i in (2,5)):
                eyes=pose.points[[2,5],:2]
                ex,ey=eyes.mean(axis=0)
                if x<ex<x+w and y<ey<y+h*.7 and 3<=np.linalg.norm(eyes[1]-eyes[0])<=w*1.2:
                    target=np.array((ex,ey))
            if sprite.opening8 is None:
                sprite.opening8=np.zeros(sprite.image.shape[:2],np.uint8)
                ox,oy=np.rint(center-meta['eye_size']/2).astype(int)
                ow,oh=np.rint(meta['eye_size']).astype(int)
                roi=sprite.image[oy:oy+oh,ox:ox+ow,3]
                sprite.opening8[oy:oy+oh,ox:ox+ow]=(roi<128).astype(np.uint8)*255
        else:
            # Toque headband sits just above the forehead; the face is not painted.
            center = meta['band_anchor']
            sx = w*1.76/max(1,sprite.bounds[2])
            sy = min(sx,h*1.30/max(1,sprite.bounds[3]))
            target = np.array((x+w/2,y+h*.10))
        linear = rotation@np.diag((sx,sy))
        matrix = np.column_stack((linear,target-linear@center)).astype(np.float32)
        if kind == 'knight':
            # Restore only current eyes through the authored transparent slit.
            mask=cv2.warpAffine(sprite.opening8,matrix,(frame.shape[1],frame.shape[0]),flags=cv2.INTER_NEAREST)
            cv2.copyTo(original,mask,frame)
        alpha_over(frame,sprite,matrix)
        if kind == 'chef' and extras:
            self._chef_extras(frame,pose,(x,y,w,h),rotation)
        if keep is not None:
            cv2.copyTo(original,keep,frame)

    def _chef_extras(self,frame,pose,face,rotation):
        x,y,w,h=face
        def place(name,center,width,base=False):
            sprite=load_asset(name)
            if sprite is None:
                self.missing=True
                return
            bx,by,bw,bh=sprite.bounds
            scale=width/max(1,bw)
            anchor=np.array((bx+bw/2,by+bh if base else by+bh/2))
            linear=rotation*scale
            matrix=np.column_stack((linear,np.asarray(center)-linear@anchor)).astype(np.float32)
            alpha_over(frame,sprite,matrix)
        nose=np.array((x+w/2,y+h*.68))
        if pose is not None and pose.valid(0):
            px,py=pose.points[0,:2]
            if x<px<x+w and y<py<y+h:
                nose=pose.points[0,:2]+(0,h*.10)
        place('chef-moustache',nose,w*.68)
        if pose is not None and pose.segment(11,12) is not None:
            shoulders=pose.points[[11,12],:2]
            shoulder=shoulders[np.argmin(shoulders[:,0])]
            place('shoulder-rat',shoulder+(0,-h*.03),w*.68,True)
        elif pose is None:
            place('shoulder-rat',(x-w*.25,y+h*1.35),w*.62,True)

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


WEAPON_LABELS = {'astronaut':'Lichtschwert','knight':'Schwert','chef':'Kuechenmesser','none':'Stift'}


def _ring(frame,x,y,r,progress):
    cv2.ellipse(frame,(x,y),(r+4,r+4),-90,0,360*progress,(255,255,255),3,cv2.LINE_AA)


def draw_choices(frame,targets,extras_target,kind,*,active=None,progress=0,extras=True):
    """The outfit circles and the Koch-Extras switch in the start menu (#158).

    ``targets`` holds one circle per outfit in ``CATALOG`` order; ``active`` is the index the
    pen rests on (``len(targets)`` = the extras switch). ``extras_target`` is None while
    the switch is hidden. Each circle previews the backdrop and head piece of its outfit.
    """
    s=config.SCALE
    x0,y0,_=targets[0]
    x1=targets[-1][0]
    draw_text(frame,'Outfit',((x0+x1)//2,y0-targets[0][2]-round(12*s)),scale=.6,
              color=(220,220,220),center=True)
    for i,((key,spec),(x,y,r)) in enumerate(zip(CATALOG.items(),targets)):
        selected=key==kind
        cv2.circle(frame,(x,y),r,(45,40,35),-1,cv2.LINE_AA)
        world=world_image(key,2*r,2*r)
        if world is not None:
            mask=np.zeros((2*r,2*r),np.uint8)
            cv2.circle(mask,(r,r),r-2,255,-1,cv2.LINE_AA)
            cv2.copyTo(world,mask,frame[y-r:y+r,x-r:x+r])
        cv2.circle(frame,(x,y),r,spec.color if selected else (130,130,130),
                   max(2,round((4 if selected else 2)*s)),cv2.LINE_AA)
        sprite=load_asset(spec.head) if spec.head else None
        if key=='astronaut':
            sprite=load_assets()[0]['helmet']
        if sprite is not None:
            sh,sw=sprite.image.shape[:2];factor=r*1.6/max(sh,sw)
            matrix=np.float32([[factor,0,x-sw*factor/2],[0,factor,y-sh*factor/2]])
            alpha_over(frame,sprite,matrix)
        else:
            draw_text(frame,'-',(x,y+round(10*s)),scale=1,center=True)
        draw_text(frame,spec.label,(x,y+r+round(20*s)),scale=.55,
                  color=spec.color if selected else (200,200,200),center=True)
        draw_text(frame,WEAPON_LABELS[key],(x,y+r+round(38*s)),scale=.42,
                  color=(170,170,170),center=True)
        if active==i:
            _ring(frame,x,y,r,progress)
    if extras_target is None:
        return
    x,y,r=extras_target
    cv2.circle(frame,(x,y),r,(70,165,240) if extras else (70,65,50),-1,cv2.LINE_AA)
    draw_text(frame,'+',(x,y+round(8*s)),scale=.7,center=True)
    draw_text(frame,'Koch-Extras: An' if extras else 'Koch-Extras: Aus',(x,y+r+round(18*s)),
              scale=.45,center=True)
    if active==len(targets):
        _ring(frame,x,y,r,progress)


@lru_cache(maxsize=3)
def _world_source(kind):
    name={'chef':'world-kitchen','knight':'world-castle','astronaut':'world-space'}.get(kind)
    if name is None:
        return None
    image=imread(ASSET_DIR/(name+'.png'))
    if image is None:
        logger.warning('Outfit world unavailable: %s',name)
    return image


@lru_cache(maxsize=6)
def world_image(kind,width,height):
    image=_world_source(kind)
    if image is None:return None
    h,w=image.shape[:2]
    factor=max(width/w,height/h)
    scaled=cv2.resize(image,(max(width,round(w*factor)),max(height,round(h*factor))))
    x=(scaled.shape[1]-width)//2;y=(scaled.shape[0]-height)//2
    return scaled[y:y+height,x:x+width].copy()
