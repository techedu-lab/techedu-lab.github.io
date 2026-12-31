# cam_map.py: 카메라 화면의 점을 책상 위 좌표(mm)로 바꾼다 (로봇에는 아무것도 보내지 않음)
import sys
import cv2
import numpy as np

# 로봇 받침 가운데에서 잰 네 표시의 위치 (x mm, y mm). 자로 재서 고친다.
MARKS = [(120, 80), (220, 80), (220, -80), (120, -80)]
source = sys.argv[1] if len(sys.argv) > 1 else '0'
clicks, matrix = [], None

def to_table(u, v):
    p = matrix @ np.array([u, v, 1.0])
    return p[:2] / p[2]

def click(event, u, v, flags, param):
    global matrix
    if event != cv2.EVENT_LBUTTONDOWN:
        return
    if len(clicks) < 4:
        clicks.append((u, v))
        print(f'{len(clicks)}번 표시', (u, v), '→', MARKS[len(clicks) - 1])
        if len(clicks) == 4:
            matrix, _ = cv2.findHomography(np.float32(clicks), np.float32(MARKS))
            if matrix is None:
                clicks.clear()
                return print('네 점이 한 줄로 놓였어요. 1번부터 다시 누르세요.')
            print('이제 아무 곳이나 누르면 좌표가 나와요.')
    else:
        x, y = to_table(u, v)
        print(f'x {round(x)}mm, y {round(y)}mm')

photo = cv2.imread(source) if not source.isdigit() else None
camera = cv2.VideoCapture(int(source)) if source.isdigit() else None
if photo is None and camera is None:
    raise SystemExit(f'{source} 사진을 열지 못했어요.')
cv2.namedWindow('camera')
cv2.setMouseCallback('camera', click)
print('MARKS에 적은 순서대로 표시 네 개를 누르세요. 끝낼 때는 q를 눌러요.')
while True:
    frame = photo.copy() if photo is not None else camera.read()[1]
    if frame is None:
        raise SystemExit('영상을 받지 못했어요. 카메라 번호를 확인하세요.')
    for i, (u, v) in enumerate(clicks):
        cv2.circle(frame, (u, v), 7, (0, 200, 255), -1)
        cv2.putText(frame, str(i + 1), (u + 10, v - 8), 0, 0.8, (0, 200, 255), 2)
    cv2.imshow('camera', frame)
    if cv2.waitKey(30) & 0xFF == ord('q'):
        break
