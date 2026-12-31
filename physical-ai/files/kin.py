# kin.py: 관절 각도로 끝점 위치를 계산한다 (로봇에는 아무것도 보내지 않음)
import numpy as np
from math import radians, degrees, sin, cos, atan2, asin

# 제조사 URDF의 관절 위치(m)와 방향(rad)
JOINTS = [((0, 0, 0.13956), (0, 0, 0)),
          ((0, 0, -0.001), (0, 1.5708, -1.5708)),
          ((-0.1104, 0, 0), (0, 0, 0)),
          ((-0.096, 0, 0.06462), (0, 0, -1.5708)),
          ((0, -0.07318, 0), (1.5708, -1.5708, 0)),
          ((0, 0.0456, 0), (-1.5708, 0, 0))]

def rot(r, p, y):
    x = np.array([[1, 0, 0], [0, cos(r), -sin(r)], [0, sin(r), cos(r)]])
    b = np.array([[cos(p), 0, sin(p)], [0, 1, 0], [-sin(p), 0, cos(p)]])
    z = np.array([[cos(y), -sin(y), 0], [sin(y), cos(y), 0], [0, 0, 1]])
    return z @ b @ x

def fk(deg):
    pos, r = np.zeros(3), np.eye(3)
    for (xyz, rpy), a in zip(JOINTS, deg):
        pos = pos + r @ np.array(xyz)
        r = r @ rot(*rpy) @ rot(0, 0, radians(a))
    return pos * 1000, r

def pose(deg):
    """끝점의 [x, y, z(mm), rx, ry, rz(도)]"""
    p, r = fk(deg)
    e = atan2(r[2, 1], r[2, 2]), asin(max(-1, min(1, -r[2, 0]))), atan2(r[1, 0], r[0, 0])
    return [round(float(v), 1) for v in p] + [round(degrees(v), 1) for v in e]

def solve(deg, dx=0, dy=0, dz=0):
    """방향은 그대로 두고 끝점만 옮기는 관절 각도. 없으면 None"""
    q = np.array(deg, float)
    p0, r0 = fk(q)
    goal = p0 + np.array([dx, dy, dz])
    def error(q):
        p, r = fk(q)
        w = sum(np.cross(r[:, i], r0[:, i]) for i in range(3)) / 2
        return np.concatenate([goal - p, w * 100])
    for _ in range(80):
        e = error(q)
        if np.linalg.norm(e) < 0.05:
            same = np.abs(fk(q)[1] - r0).max() < 0.01      # 방향이 그대로인지 확인
            return [round(float(v), 2) for v in q] if same else None
        jac = np.array([(error(q + d) - e) / 0.01 for d in np.eye(6) * 0.01]).T
        q = q - jac.T @ np.linalg.solve(jac @ jac.T + 0.01 * np.eye(6), e)
    return None
