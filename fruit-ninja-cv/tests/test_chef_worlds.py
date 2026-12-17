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


def test_chef_extras_setting_preserves_outfit_and_ignores_old_world_switch(tmp_path):
    path=tmp_path/'settings.json'
    path.write_text('{"outfit_world": false}',encoding='utf-8')   # written by #156, no longer read
    cameras.save_outfit(path,'chef')
    assert cameras.load_chef_extras(path) is True                  # default: on
    cameras.save_chef_extras(path,False)
    assert cameras.load_chef_extras(path) is False
    assert cameras.load_outfit(path)=='chef'


def test_menu_choices_show_every_outfit_and_the_extras_switch(monkeypatch):
    texts=[]
    monkeypatch.setattr(outfits,'draw_text',lambda frame,text,*a,**k:texts.append(text))
    import main as m
    w,h=960,540
    frame=np.full((h,w,3),90,np.uint8)
    outfits.draw_choices(frame,m.outfit_targets(w,h),m.extras_target(w,h),'chef',
                         active=1,progress=.5,extras=False)
    assert all(spec.label in texts for spec in outfits.CATALOG.values())
    assert 'Koch-Extras: Aus' in texts
    texts.clear()                                   # another outfit: no extras switch
    outfits.draw_choices(frame,m.outfit_targets(w,h),None,'knight',extras=True)
    assert not any(t.startswith('Koch-Extras') for t in texts)


@pytest.mark.parametrize('kind',['chef','knight','astronaut','none'])
def test_backdrop_follows_the_outfit(monkeypatch,tmp_path,kind):
    import main as m
    from loop_harness import FakeCamera,green_frame,run_loop
    path=tmp_path/'settings.json'
    cameras.save_outfit(path,kind)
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
    others=[outfits.world_image(k,m.config.WIDTH,m.config.HEIGHT) for k in ('chef','knight','astronaut')]
    for world,back,person,before in seen:
        if selected is None:                    # no outfit: the usual space backdrop
            assert not any(np.array_equal(world,o) for o in others)
        else:
            assert np.array_equal(world,selected)
        assert np.array_equal(back,world[0,-1])
        assert np.array_equal(person,before)


@pytest.mark.parametrize('kind',['chef','knight'])
def test_menu_extras_switch_works_only_for_the_chef(monkeypatch,tmp_path,kind):
    import main as m
    from loop_harness import FakeCamera,green_frame,run_loop
    cameras.save_outfit(tmp_path/'settings.json',kind)
    monkeypatch.setattr(m,'initial_state',lambda identifier:m.STATE_MENU)
    states=[]
    original=m.GameLoop._menu_screen
    def record(loop,f):
        original(loop,f)
        states.append((loop.chef_extras,loop.state))
    monkeypatch.setattr(m.GameLoop,'_menu_screen',record)
    def click(n,mouse):
        if n in (1,3):
            x,y,_=m.extras_target(m.config.WIDTH,m.config.HEIGHT)
            mouse(cv2.EVENT_LBUTTONDOWN,x,y,0,None)
    run_loop(monkeypatch,tmp_path,FakeCamera([green_frame()]),3,on_frame=click,
             BG_MODE='off',SUIT_ENABLED=False,SABER_ENABLED=False)
    assert all(s[1]==m.STATE_MENU for s in states)
    if kind=='chef':
        assert [s[0] for s in states]==[True,False,False]
        assert cameras.load_chef_extras(tmp_path/'settings.json') is False
    else:                                            # hidden switch: a click there does nothing
        assert [s[0] for s in states]==[True,True,True]
        assert cameras.load_chef_extras(tmp_path/'settings.json') is True
