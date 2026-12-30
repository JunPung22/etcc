#!/usr/bin/env python3
"""No ROS node or hardware motion: strict load and dummy inference test."""
import argparse
import sys
from pathlib import Path
import numpy as np
import cv2
import torch
import transformers
from cv_bridge import CvBridge
import rclpy

root = Path(__file__).resolve().parent / 'tomato_m0609'
sys.path.insert(0, str(root))
from tomato_m0609.segmentation import TomatoSegmenter, class_ids

p = argparse.ArgumentParser()
p.add_argument('--size', type=int, default=512)
p.add_argument('--device', default='auto')
p.add_argument('--image', type=Path)
a = p.parse_args()
assert sys.version_info[:2] == (3, 10), 'ROS Humble requires system Python 3.10 here'
assert np.__version__.split('.')[0] == '1', 'NumPy 1.x required for Humble cv_bridge'
assert transformers.__version__ == '5.10.1', 'Use the checkpoint Transformers version'
print('Python', sys.version, '\nTorch', torch.__version__, 'CUDA', torch.cuda.is_available(), '\nTransformers', transformers.__version__, 'NumPy', np.__version__)
model = TomatoSegmenter(root/'models/tomato_segformer.pt', size=a.size, device=a.device)
print('Classes:', model.classes, '| selected', class_ids(model.classes, ['Light Red', 'Red']))
image = cv2.imread(str(a.image)) if a.image else np.zeros((480, 640, 3), np.uint8)
assert image is not None
bridge = CvBridge()
assert bridge.imgmsg_to_cv2(bridge.cv2_to_imgmsg(image, 'bgr8'), 'bgr8').shape == image.shape
for i in range(3):
    labels, conf, elapsed = model.predict(image)
    assert labels.shape == image.shape[:2] and conf.shape == labels.shape and np.isfinite(conf).all()
    print(f'Inference {i+1}: {elapsed*1000:.1f} ms | device={model.device}')
if elapsed > 0.7:
    print('WARNING: inference may exceed live freshness budget. Try TOMATO_MODEL_SIZE=384 or a verified JetPack CUDA wheel. Do not relax target freshness to hide latency.')
print('Vision preflight passed (no hardware movement).')
