from pathlib import Path

import cv2
import numpy as np
from scipy.spatial import ConvexHull
from scipy.stats import qmc


class BenchLight:
    """Integrate visibility of area light and skylight rays on the optical plate."""
    def __init__(self, geometries):
        self.lo = np.array([-.82, -.69])
        self.extent = np.array([1.78, 1.35])
        self.size = (768, 584)
        self.xy_to_tex = (np.array(self.size)-1) / self.extent
        self.hulls = {}
        for name, geometry in geometries.items():
            if name == 'world':
                continue
            points = np.unique(geometry[:, :3], axis=0)
            self.hulls[name] = points[ConvexHull(points).vertices]
        # Expected incoming area source just left of/behind the camera. A
        # stratified disk gives smooth penumbrae whose radius increases with
        # the distance between the occluder and the actual receiving plane.
        sample = qmc.Halton(2, scramble=True, seed=9049).random(34)
        radius = np.sqrt(sample[:, 0])
        disk = radius[:,None] * np.column_stack([np.cos(2*np.pi*sample[:,1]),
                                                 np.sin(2*np.pi*sample[:,1])])
        self.key_slopes = np.array([-.50,-.65]) + disk * np.array([.59, .46])
        directions = qmc.Halton(2, scramble=True, seed=7123).random(24)
        azimuth = directions[:,0] * 2*np.pi
        tangent = np.sqrt(directions[:,1] / (1.13-directions[:,1]))
        self.fill_slopes = (np.column_stack([np.cos(azimuth),np.sin(azimuth)]) *
                            tangent[:, None])
        self.mask = np.zeros(self.size[::-1], np.uint8)

    def _visibility(self, placed, slopes):
        amounts = np.zeros(self.mask.shape, np.float32)
        for direction in slopes:
            self.mask.fill(0)
            for xy, height in placed:
                sample = xy - height * direction * self.xy_to_tex
                polygon = cv2.convexHull(np.rint(sample*8).astype(np.int32))
                cv2.fillConvexPoly(self.mask, polygon, 255, lineType=cv2.LINE_8, shift=3)
            cv2.accumulate(self.mask, amounts)
        return cv2.GaussianBlur(amounts/(len(slopes)*255.),(0,0),2.2)

    def shadow(self, models):
        placed = []
        for name, vertices in self.hulls.items():
            model = models[name]
            w = vertices @ model[:3,:3].T + model[:3,3]
            placed.append(((w[:,:2] - self.lo)*self.xy_to_tex, (w[:,2:3]+.008).clip(0)))
        # Base mounting plate casts a tight contact shadow even at grazing view.
        plate = np.array([[-.108,-.108],[.108,-.108],[.108,.108],[-.108,.108]])
        placed.append(((plate-self.lo)*self.xy_to_tex,np.full((4,1),.008)))
        direct = self._visibility(placed,self.key_slopes)
        ambient = self._visibility(placed,self.fill_slopes)
        return np.uint8(np.rint(np.clip(1.-.38*direct-.45*ambient,0,1)*255))
