import cv2
import numpy as np
import pytest
import outfits
import cameras
from test_pose_tracking import sample_pose


def test_worlds_local_cached_and_proportional():
    for kind in ('chef','knight','astronaut'):
        world=outfits.world_image(kind,640,360)
        assert world.shape==(360,640,3)
        assert outfits.world_image(kind,640,360) is world
    assert outfits.world_image('none',640,360) is None


def test_chef_extras_face_band_and_shoulder_follow_pose():
    raw=np.full((400,500,3),90,np.uint8)
    renderer=outfits.OutfitRenderer()
    pose=sample_pose();pose.points[[11,12],:2]=((200,270),(300,270))
    plain=raw.copy();extra=raw.copy()
    renderer.draw_head(plain,raw,'chef',(210,130,80,100),pose,now=1,source=0,extras=False)
    renderer.draw_head(extra,raw,'chef',(210,130,80,100),pose,now=1,source=0,extras=True)
    assert np.array_equal(extra[155:182,225:275],plain[155:182,225:275])
    assert np.any(extra[190:210,220:280]!=plain[190:210,220:280])
    assert np.any(extra[200:275,165:235]!=plain[200:275,165:235])
    pose.confidence[[11,12]]=0
    lost=raw.copy()
    renderer.draw_head(lost,raw,'chef',None,None,now=2,source=0,extras=True)
    assert np.array_equal(lost,raw)


def test_world_preferences_preserve_settings(tmp_path):
    path=tmp_path/'settings.json'
    cameras.save_outfit(path,'chef')
    cameras.save_outfit_options(path,False,False)
    assert cameras.load_outfit_options(path)==(False,False)
    assert cameras.load_outfit(path)=='chef'


def test_panel_keeps_existing_selection_targets_and_adds_options():
    ts=outfits.targets(960,540)
    assert len(ts)==7
    assert ts[4][0]==480  # existing OK target
    frame=np.full((540,960,3),90,np.uint8)
    outfits.draw_panel(frame,'chef',matching_world=True,extras=True)


@pytest.mark.parametrize('kind',['chef','knight','astronaut'])
@pytest.mark.parametrize('matching',[True,False])
def test_real_loop_composites_selected_world_and_preserves_camera(monkeypatch,tmp_path,kind,matching):
    import main as m
    from loop_harness import FakeCamera,green_frame,run_loop
    path=tmp_path/'settings.json'
    cameras.save_outfit(path,kind)
    cameras.save_outfit_options(path,matching,True)
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    original=m.background.composite_space
    seen=[]
    def composite(frame,mask,world,**kwargs):
        before=frame[200,200].copy()
        result=original(frame,mask,world,**kwargs)
        seen.append((world,result[0,-1].copy(),result[200,200].copy(),before))
        return result
    monkeypatch.setattr(m.background,'composite_space',composite)
    run_loop(monkeypatch,tmp_path,FakeCamera([green_frame()]),2,
             BG_MODE='greenscreen',SUIT_ENABLED=False,SABER_ENABLED=False)
    assert seen
    selected=outfits.world_image(kind,m.config.WIDTH,m.config.HEIGHT)
    for world,back,person,before in seen:
        assert np.array_equal(world,selected) == matching
        assert np.array_equal(back,world[0,-1])
        assert np.array_equal(person,before)


def test_real_menu_toggles_options_saves_and_closes(monkeypatch,tmp_path):
    import main as m
    from loop_harness import FakeCamera,green_frame,run_loop
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    states=[]
    original=m.GameLoop._outfit_screen
    def record(loop,f):
        original(loop,f)
        states.append((loop.matching_world,loop.chef_extras,loop.outfit_open))
    monkeypatch.setattr(m.GameLoop,'_outfit_screen',record)
    def click(n,mouse):
        if n==1:
            x,y,w,h=outfits.button(m.config.WIDTH,m.config.HEIGHT)
            mouse(cv2.EVENT_LBUTTONDOWN,x+w//2,y+h//2,0,None)
        elif n in (2,3,4):
            x,y,_=outfits.targets(m.config.WIDTH,m.config.HEIGHT)[{2:5,3:6,4:4}[n]]
            mouse(cv2.EVENT_LBUTTONDOWN,x,y,0,None)
    run_loop(monkeypatch,tmp_path,FakeCamera([green_frame()]),6,on_frame=click,
             BG_MODE='off',SUIT_ENABLED=False,SABER_ENABLED=False)
    assert (False,True,True) in states
    assert states[-1]==(False,False,False)
    assert cameras.load_outfit_options(tmp_path/'settings.json')==(False,False)
