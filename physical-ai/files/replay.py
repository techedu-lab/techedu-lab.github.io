# replay.py: 저장한 자세를 차례로 지나간다.  예) python3 replay.py 위 집게100 아래 집게20 위
import json, os, re, sys
import arm

if not os.path.exists(arm.POINTS):
    raise SystemExit(f'{arm.POINTS}가 없어요. teach.py로 자세를 먼저 저장하세요.')
points = json.load(open(arm.POINTS))
plan = [int(re.sub(r'\D', '', w)) if re.fullmatch(r'(집게|grip)\d+', w) else w for w in sys.argv[1:]]
for name in plan:
    if isinstance(name, int) and not (0 <= name <= 100 and os.environ.get("GRIPPER") in ("1", "3", "4")):
        raise SystemExit("집게 종류와 범위부터 확인하세요.")
    if isinstance(name, str) and not arm.valid(points.get(name)):
        raise SystemExit(f'{name} 자세가 없어요. 저장한 자세: {list(points)}')
    if isinstance(name, str) and any(not lo <= q <= hi for q,lo,hi in zip(points[name],arm.LOW,arm.HIGH)):
        raise SystemExit("저장한 자세가 실습 범위를 벗어났어요.")
for name in plan:
    if isinstance(name, int):
        if not arm.grip(name):
            break
        continue
    start, goal = arm.angles(), points[name]
    count = int(arm.far(start, goal) // 5) + 1        # 5도 넘게 건너뛰지 않게 나눈다
    print(f'\n다음 자세: {name} ({count}번에 나눠 움직여요)')
    if not arm.ask('지나갈 길이 비어 있나요?'):
        break
    for i in range(1, count + 1):
        middle = [a + (b - a) * i / count for a, b in zip(start, goal)]
        if not arm.move(middle, confirm=arm.REAL):    # 실물은 5도마다 다시 묻는다
            raise SystemExit('도중에 끝냈어요. 자동으로 돌아가지 않아요.')
else:
    print('\n끝났어요.')
