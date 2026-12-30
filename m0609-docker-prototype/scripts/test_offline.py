#!/usr/bin/env python3
"""ROS-free synthetic regression tests for the geometry and identity helpers."""
import ast
import math
from pathlib import Path
import sys
import cv2
import numpy as np
root = Path(__file__).resolve().parent/'tomato_m0609'
sys.path.insert(0,str(root))
from tomato_m0609.segmentation import build_target_mask, class_ids
p = root/'tomato_m0609/detector.py'
tree=ast.parse(p.read_text())
names={'split_red_component','tomato_contours','update_tracks','choose_target','contour_median_depth','deproject_pixel'}
ns={'np':np,'math':math,'cv2':cv2}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),str(p),'exec'),ns)
contours=ns['tomato_contours']; tracks_fn=ns['update_tracks']; choose=ns['choose_target']
classes=['Background','Green','Breakers','Turning','Pink','Light Red','Red','Leaf','Stem']; ids=class_ids(classes,['Light Red','Red'])
labels=np.zeros((240,320),np.uint8)
cv2.circle(labels,(85,100),36,6,-1);cv2.circle(labels,(210,110),35,5,-1);cv2.circle(labels,(160,200),20,1,-1)
mask=build_target_mask(labels,np.ones(labels.shape,np.float32),ids)
found=contours(mask,1500,.18)
assert len(found)==2,len(found)
assert mask[200,160]==0
# Touching fruit of same semantic class: geometric splitting only, not instance network.
labels.fill(0);cv2.circle(labels,(123,100),36,6,-1);cv2.circle(labels,(183,100),36,6,-1)
mask2=build_target_mask(labels,np.ones(labels.shape,np.float32),ids)
assert len(contours(mask2,1500,.18))==2
# Depth must be finite, supported, and inside the semantic mask.
depth=np.full(mask.shape,600,np.uint16)
assert abs(ns['contour_median_depth'](depth,found[0][1],'16UC1',.1,1.5,mask)-.6)<1e-5
assert ns['contour_median_depth'](np.zeros_like(depth),found[0][1],'16UC1',.1,1.5,mask) is None

def cand(u,x,z=.6):return dict(u=u,v=100,xyz=(x,0.,z),area=3000,contour=found[0][1])
tracks={}; next_id=1; ready=[]
for i in range(3):
    tracks,ready,next_id=tracks_fn(tracks,[cand(80,-.12+i*.001),cand(210,.05+i*.001)],next_id,i*200_000_000,3.,3,35.,.035)
assert len(ready)==2 and choose(ready,0)['id']==2
assert abs(choose(ready,1)['xyz'][0]+.119)<1e-9
tracks,ready,next_id=tracks_fn(tracks,[],next_id,600_000_000,3.,3,35.,.035)
assert not ready and len(tracks)==2
for t in range(3):
    tracks,ready,next_id=tracks_fn(tracks,[cand(80,-.12)],next_id,800_000_000+t*200_000_000,3.,3,35.,.035)
assert len(ready)==1 and ready[0]['id']==1
tracks,ready,next_id=tracks_fn(tracks,[],next_id,5_000_000_000,3.,3,35.,.035)
assert not tracks and not ready
# Ambiguous two observations near same prior identity cannot become usable.
tracks,ready,next_id=tracks_fn({},[cand(100,.0)],1,0,3.,1,35.,.035)
tracks,ready,next_id=tracks_fn(tracks,[cand(99,-.005),cand(101,.005)],next_id,100_000_000,3.,1,35.,.035)
assert not ready
print('PASS: ripe semantic mask, separate/touching blobs, depth, median, ID persistence, expiry, ambiguous association')
