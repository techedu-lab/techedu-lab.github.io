# teach.py: 조금씩 움직이며 자세를 저장한다. 관절 힘은 풀지 않는다.
# 한글을 넣기 어려운 곳에서는 저장=save, 집게=grip, 끝=end 로 쓴다.
import json, math, os
import arm, kin

points = json.load(open(arm.POINTS)) if os.path.exists(arm.POINTS) else {}

def slide(axis, mm):
    """끝점을 x, y, z 방향으로 옮긴다"""
    now = arm.angles()
    print('끝점', kin.pose(now)[:3])
    if not math.isfinite(mm) or abs(mm) > 10:
        return print('한 번에 10mm까지만 옮겨요.')
    target = kin.solve(now, **{'d' + axis: mm})
    if target is None:
        return print('이 자세에서는 그쪽으로 갈 수 없어요.')
    if arm.move(target, confirm=arm.REAL):
        print('끝점', kin.pose(arm.angles())[:3])

print('2 -5   J2를 -5도        z -10  끝점을 10mm 아래로')
print('저장 위   지금 자세 저장     집게 40   집게를 40까지     끝')
while True:
    try:
        word = input('> ').split()
        if word[0] in ('끝', 'end'):
            break
        elif word[0] in ('저장', 'save'):
            points[word[1]] = [round(v, 2) for v in arm.angles()]
            with open(arm.POINTS, 'w') as f:
                json.dump(points, f, ensure_ascii=False, indent=1)
            print('저장했어요:', word[1], points[word[1]])
        elif word[0] in ('집게', 'grip'):
            arm.grip(int(word[1]))
        elif word[0] in ('x', 'y', 'z'):
            slide(word[0], float(word[1]))
        elif word[0] in ('1', '2', '3', '4', '5', '6'):
            target = arm.angles()
            target[int(word[0]) - 1] += float(word[1])
            arm.move(target, confirm=arm.REAL)
        else:
            print('알 수 없는 명령이에요.')
    except (KeyboardInterrupt, EOFError):
        break
    except (IndexError, ValueError):
        print('값이 빠졌거나 숫자가 아니에요. 예) 2 -5')
