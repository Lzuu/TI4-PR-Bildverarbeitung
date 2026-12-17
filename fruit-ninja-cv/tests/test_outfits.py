"""Comic outfits: paired selection, face retention and tracked weapon geometry."""
import json
import cv2
import numpy as np
import pytest

import cameras
import outfits
from lightsaber import Saber


def test_selection_pairs_and_settings_preserve_other_preferences(tmp_path):
    p = tmp_path/'settings.json'
    p.write_text(json.dumps({'zoom':1.5, 'outfit':'invalid'}))
    assert outfits.normalize(cameras.load_outfit(p)) == 'astronaut'
    for kind in ('knight','chef','none','astronaut'):
        cameras.save_outfit(p,kind)
        assert cameras.load_outfit(p) == kind
    assert json.loads(p.read_text())['zoom'] == 1.5
    assert outfits.CATALOG['knight'].weapon == 'knight-sword'
    assert outfits.CATALOG['chef'].weapon == 'chef-knife'


@pytest.mark.parametrize('kind',['knight','chef'])
def test_generated_asset_alpha_and_head_preserves_real_eyes(kind):
    renderer = outfits.OutfitRenderer()
    raw = np.full((400,500,3),(80,140,200),np.uint8)
    cv2.circle(raw,(245,174),5,(20,30,40),-1)
    original = raw.copy()
    out = raw.copy()
    renderer.draw_head(out,raw,kind,(210,130,80,100),None,now=1,source=0,extras=False)
    assert np.array_equal(raw,original)
    assert np.array_equal(out[166:171,230:270],raw[166:171,230:270])
    if kind=='knight':
        assert np.any(out[185:215,230:270]!=raw[185:215,230:270])
    else:
        assert np.array_equal(out[155:210,230:270],raw[155:210,230:270])
    assert np.any(out != raw)
    asset = outfits.load_asset(outfits.CATALOG[kind].head)
    assert asset.image.shape[2] == 4 and asset.image[:,:,3].min() == 0
    assert asset.image[:,:,3].max() >= 250


@pytest.mark.parametrize('kind',['chef','knight'])
@pytest.mark.parametrize('size',[(45,60),(90,110),(120,165)])
@pytest.mark.parametrize('angle',[-25,0,25])
def test_headwear_material_proportions_and_opening_follow_face(monkeypatch,kind,size,angle):
    """Check actual authored material bounds, independent of canvas padding/roll."""
    from types import SimpleNamespace
    w,h=size;face=(300,300,w,h)
    raw=np.full((800,800,3),90,np.uint8)
    renderer=outfits.OutfitRenderer()
    renderer.tracker=SimpleNamespace(reset=lambda:None,_head=lambda *a,**kw:(face,angle))
    drawn=[]
    monkeypatch.setattr(outfits,'alpha_over',lambda frame,sprite,matrix:drawn.append((sprite,matrix)))
    renderer.draw_head(raw.copy(),raw,kind,face,None,now=1,source=0,extras=False)
    sprite,matrix=drawn[0]
    bx,by,bw,bh=sprite.bounds
    corners=np.float32([[[bx,by],[bx+bw,by],[bx+bw,by+bh],[bx,by+bh]]])
    corners=cv2.transform(corners,matrix)[0]
    radians=np.radians(angle)
    undo=np.float32([[np.cos(radians),np.sin(radians)],[-np.sin(radians),np.cos(radians)]])
    local=(corners-(300+w/2,300+h*.51))@undo.T
    if kind=='chef':
        assert 1.72*w <= np.ptp(local[:,0]) <= 1.85*w
        assert np.ptp(local[:,1]) <= 1.4*h
    else:
        # A compact helmet ends close to the chin, not down on the chest.
        assert local[:,1].max() <= .78*h
        assert np.ptp(local[:,1]) <= 2.0*h  # including feather
        meta=outfits.asset_meta(outfits.CATALOG[kind].head)
        aperture=np.asarray(meta['eye_center'])
        projected=cv2.transform(np.float32([[aperture]]),matrix)[0,0]
        rotation=undo.T
        expected=np.array((300+w/2,300+h*.51))+rotation@np.array((0,-h*.13))
        assert np.allclose(projected,expected,atol=.1)


def test_knight_slit_follows_valid_eyes_and_only_restores_slit(monkeypatch):
    from types import SimpleNamespace
    from test_pose_tracking import sample_pose
    raw=np.full((500,600,3),(30,140,210),np.uint8)
    frame=np.full_like(raw,70)
    pose=sample_pose();pose.points[[2,5],:2]=((272,195),(304,199))
    renderer=outfits.OutfitRenderer()
    renderer.tracker=SimpleNamespace(reset=lambda:None,_head=lambda *a,**kw:((240,160,100,130),0))
    matrices=[];original=outfits.alpha_over
    copied=[];copy_to=cv2.copyTo
    def restore(src,mask,dst):
        copied.append(mask.copy());return copy_to(src,mask,dst)
    monkeypatch.setattr(cv2,'copyTo',restore)
    def draw(dst,sprite,matrix):
        matrices.append(matrix);original(dst,sprite,matrix)
    monkeypatch.setattr(outfits,'alpha_over',draw)
    renderer.draw_head(frame,raw,'knight',(240,160,100,130),pose,now=1,source=0)
    meta=outfits.asset_meta(outfits.CATALOG['knight'].head)
    center=cv2.transform(np.float32([[meta['eye_center']]]),matrices[0])[0,0]
    assert np.allclose(center,(288,197),atol=.1)
    assert np.array_equal(frame[195:200,270:305],raw[195:200,270:305])
    assert np.any(frame[225:260,270:310]!=raw[225:260,270:310])
    # Face restoration must not paste a large original-image oval around the shell.
    assert copied and cv2.boundingRect(copied[0])[3] <= 130*.25


def test_head_loss_and_source_change_do_not_leave_floating_hat():
    renderer = outfits.OutfitRenderer()
    raw = np.full((400,500,3),90,np.uint8)
    renderer.draw_head(raw.copy(),raw,'chef',(210,130,80,100),None,now=1,source=0)
    out = raw.copy()
    renderer.draw_head(out,raw,'chef',None,None,now=1.5,source=0)
    assert np.array_equal(out,raw)
    renderer.draw_head(out,raw,'chef',None,None,now=1.6,source=1)
    assert np.array_equal(out,raw)


def test_head_survives_two_scheduled_skips_at_low_camera_rate():
    renderer=outfits.OutfitRenderer()
    raw=np.full((400,500,3),90,np.uint8)
    renderer.draw_head(raw.copy(),raw,'chef',(210,130,80,100),None,now=1,source=0)
    for now in (1.125,1.25):
        out=raw.copy()
        renderer.draw_head(out,raw,'chef',None,None,now=now,source=0)
        assert np.any(out != raw)
    out=raw.copy()
    renderer.draw_head(out,raw,'chef',None,None,now=1.75,source=0)
    assert np.array_equal(out,raw)


def test_no_outfit_keeps_current_pen_visible_over_replaced_background(monkeypatch,tmp_path):
    import main as m
    from loop_harness import FakeCamera,green_frame,with_pen,run_loop
    cameras.save_outfit(tmp_path/'settings.json','none')
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    monkeypatch.setattr(m.background,'greenscreen_mask',lambda frame,**k:np.zeros(frame.shape[:2],np.uint8))
    seen=[]
    original=m.GameLoop._draw_outfit_head
    def show(loop,f):
        original(loop,f)
        seen.append((f.frame[300,350].copy(),f.clean[300,350].copy()))
    monkeypatch.setattr(m.GameLoop,'_draw_outfit_head',show)
    run_loop(monkeypatch,tmp_path,FakeCamera([with_pen(green_frame(),350)]),2,
             BG_MODE='greenscreen',SUIT_ENABLED=True,SABER_ENABLED=True)
    assert seen and all(np.array_equal(a,b) for a,b in seen)


@pytest.mark.parametrize('kind',['knight','chef'])
def test_weapon_grip_and_tip_transform_follow_tracking_and_clip(kind):
    saber = Saber((250,50),(250,260),(250,310))
    frame = np.full((400,500,3),70,np.uint8)
    renderer = outfits.OutfitRenderer()
    assert renderer.draw_weapon(frame,saber,kind)
    assert np.any(frame != 70)
    meta = outfits.asset_meta(outfits.CATALOG[kind].weapon)
    matrices = outfits.weapon_matrices(saber,meta)
    for matrix, anchors, targets in matrices:
        assert np.allclose(cv2.transform(np.array([anchors],np.float32),matrix)[0],targets,atol=.01)
    renderer.draw_weapon(frame,Saber((-20,-100),(-20,-20),(-20,30)),kind)
    assert np.all(frame[:,300:] == 70)


def test_none_does_not_draw_head_or_weapon():
    renderer = outfits.OutfitRenderer()
    raw = np.full((300,400,3),90,np.uint8)
    out = raw.copy()
    renderer.draw_head(out,raw,'none',(150,80,80,100),None,now=1,source=0)
    assert not renderer.draw_weapon(out,Saber((100,30),(100,150),(100,190)),'none')
    assert np.array_equal(out,raw)


def test_real_menu_selects_pairs_saves_and_resets_tracking(monkeypatch,tmp_path):
    import main as m
    from loop_harness import FakeCamera,green_frame,with_pen,run_loop
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    loops=[]
    original=m.GameLoop._set_outfit
    def record(loop,kind):
        original(loop,kind)
        loops.append((loop.outfit_id,loop.outfit_renderer.source,loop.suit_renderer.last_parts))
    monkeypatch.setattr(m.GameLoop,'_set_outfit',record)
    def click(n,mouse):                       # the outfit circles sit in the menu itself (#158)
        if n in (1,2,3,4):
            idx={1:1,2:2,3:3,4:0}[n]
            x,y,_=m.outfit_targets(m.config.WIDTH,m.config.HEIGHT)[idx]
            mouse(cv2.EVENT_LBUTTONDOWN,x,y,0,None)
    run_loop(monkeypatch,tmp_path,FakeCamera([with_pen(green_frame(),200)]),6,on_frame=click,
             BG_MODE='greenscreen',SUIT_ENABLED=True,SABER_ENABLED=True,frame_interval=1/30)
    assert [r[0] for r in loops] == ['knight','chef','none','astronaut']
    assert all(r[1] is None and not r[2] for r in loops)
    assert cameras.load_outfit(tmp_path/'settings.json') == 'astronaut'


def test_custom_head_works_without_background_or_a_pen(monkeypatch,tmp_path):
    import main as m
    from loop_harness import FakeCamera,green_frame,run_loop
    from test_main_loop import CountingIdentifier
    cameras.save_outfit(tmp_path/'settings.json','chef')
    seen=[]
    original=outfits.OutfitRenderer.draw_head
    def record(self,frame,raw,*args,**kwargs):
        before=frame.copy();original(self,frame,raw,*args,**kwargs)
        seen.append(np.any(before != frame))
    monkeypatch.setattr(outfits.OutfitRenderer,'draw_head',record)
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    run_loop(monkeypatch,tmp_path,FakeCamera([green_frame()]),6,identifier=CountingIdentifier(),
             BG_MODE='off',SUIT_ENABLED=False,SABER_ENABLED=False,frame_interval=1/30)
    assert seen and all(seen)


def test_pen_dwell_on_an_outfit_circle_selects_it_and_stays_in_the_menu(monkeypatch,tmp_path):
    import main as m
    from dwell import DwellTracker
    from loop_harness import FakeCamera,green_frame,with_pen,run_loop
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    x,y,_=m.outfit_targets(m.config.WIDTH,m.config.HEIGHT)[1]          # Ritter
    points=[(40,40)]*3+[(x,y)]*8
    frames=[with_pen(green_frame(),round(px),round(py)+30) for px,py in points]
    camera=FakeCamera(frames)
    monkeypatch.setattr(m,'DwellTracker',lambda hold:DwellTracker(hold,time_fn=lambda:camera.reads/30))
    states=[]
    original=m.GameLoop._menu_screen
    def record(loop,f):
        original(loop,f)
        states.append(loop.state)
    monkeypatch.setattr(m.GameLoop,'_menu_screen',record)
    run_loop(monkeypatch,tmp_path,camera,len(frames),BG_MODE='off',SUIT_ENABLED=False,
             SABER_ENABLED=False,DWELL_SECONDS=.05,frame_interval=1/30)
    assert cameras.load_outfit(tmp_path/'settings.json') == 'knight'
    assert set(states) == {m.STATE_MENU}
    assert not (tmp_path/'hs.json').exists()


def test_missing_assets_are_logged_and_weapon_has_controlled_fallback(monkeypatch,tmp_path,caplog):
    outfits.load_asset.cache_clear();outfits.asset_meta.cache_clear()
    monkeypatch.setattr(outfits,'ASSET_DIR',tmp_path)
    try:
        renderer=outfits.OutfitRenderer()
        frame=np.full((300,400,3),90,np.uint8)
        saber=Saber((100,30),(100,150),(100,190))
        renderer.draw_weapon(frame,saber,'chef')
        assert renderer.missing and np.any(frame != 90)
        assert 'Outfit asset unavailable' in caplog.text
        count=len(caplog.records)
        renderer.draw_weapon(frame,saber,'chef')
        assert len(caplog.records)==count  # failures are cached, not logged every frame
    finally:
        outfits.load_asset.cache_clear();outfits.asset_meta.cache_clear()
