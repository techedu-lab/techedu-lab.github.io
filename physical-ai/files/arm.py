# arm.py: 로봇에 명령을 보내기 전에 거치는 안전 장치
# 그냥 실행하면 가짜 로봇에 연결한다. 실물은 ARM=real python3 teach.py 처럼 그때마다 적는다.
import fcntl, math, os, sys, termios, time
import pymycobot
import kin

REAL = os.environ.get('ARM') == 'real'
FAKE = os.path.expanduser('~/.mycobot_lab_sim')   # fake_arm.py가 만드는 가짜 포트
PORT = '/dev/ttyS1' if REAL else FAKE
POINTS = 'points_real.json' if REAL else 'points.json'   # 연습 자세와 실물 자세를 섞지 않는다
LOW = [-167, -134, -149, -144, -154, -179]
HIGH = [167, 134, 149, 144, 159, 179]
MAX_STEP = 10    # 한 번에 움직일 수 있는 각도
MAX_SPEED = 10   # 1~100 가운데
FLOOR = 150      # 끝판(집게를 다는 판)이 내려갈 수 있는 높이(mm)

def explain(kind, error, trace):
    """긴 영어 오류 대신 무엇을 할지 알려 준다"""
    if issubclass(kind, OSError):
        print('로봇과 연결이 끊겼어요. 전원과 케이블을 확인하고 다시 실행하세요.')
    elif issubclass(kind, KeyboardInterrupt):
        print('\n끝냈어요.')
    else:
        sys.__excepthook__(kind, error, trace)

if pymycobot.__version__ != '4.0.8':
    raise SystemExit('pymycobot 4.0.8이 아니에요. source .venv/bin/activate를 먼저 넣으세요.')
if REAL and not sys.stdin.isatty():
    raise SystemExit('실물은 터미널에서 직접 실행하세요.')
if REAL and not os.path.exists(PORT):
    raise SystemExit(f'{PORT}가 없어요. 로봇 안에서 실행했나요?')
if not REAL and not (os.path.exists(PORT) and os.path.realpath(PORT).startswith('/dev/pts/')):
    raise SystemExit('가짜 로봇이 꺼져 있어요. 다른 터미널에서 python3 fake_arm.py를 먼저 켜세요.')
print('연결할 로봇:', '★ 실물 ★' if REAL else '가짜 로봇')
try:
    mc = pymycobot.MyCobot280RDKX5(PORT, 1000000)
    fcntl.flock(mc._serial_port.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)   # 우리 프로그램끼리 함께 쓰지 못하게
except OSError as e:
    raise SystemExit(f'포트를 열지 못했어요. 로봇을 쓰는 다른 프로그램이 있는지, 포트 권한이 있는지 보세요. ({e})')
send = mc._write

def clean_send(command):
    """늦게 온 옛 대답을 버리고 보낸다. SDK는 버리지 않아서 대답이 한 칸씩 밀릴 수 있다."""
    mc._serial_port.read(mc._serial_port.in_waiting)
    return send(command)

mc._write = clean_send
sys.excepthook = explain
time.sleep(0.5)

def valid(v):
    return isinstance(v, list) and len(v) == 6 and all(type(x) in (int, float) and math.isfinite(x) for x in v)

def read(func):
    """숫자 여섯 개가 올 때까지 다섯 번 읽어 본다"""
    for _ in range(5):
        v = func()
        if valid(v):
            return v
        time.sleep(0.2)
    raise SystemExit('로봇이 대답하지 않아요. 전원과 포트를 확인하세요.')

def angles():
    q = read(mc.get_angles)
    if REAL and q[0] == q[1] == q[2] == 0:      # 읽기에 실패했을 때도 0이 온다
        raise SystemExit('J1~J3이 모두 0°로 나왔어요. 실제 자세와 비교해 보고 선생님께 알리세요.')
    return q

def coords():
    return read(mc.get_coords)

def far(a, b):
    return max(abs(x - y) for x, y in zip(a, b))

def ask(text):
    if sys.stdin.isatty():
        termios.tcflush(sys.stdin, termios.TCIFLUSH)    # 미리 눌러 둔 y는 버린다
    return input(text + ' 움직이려면 y와 Enter: ').strip().lower() == 'y'

def settled(target=None, seconds=15):
    """멈춘 것을 세 번 이어서 확인한다. target이 있으면 그 자세인지도 본다."""
    end, good = time.time() + seconds, 0
    while time.time() < end and good < 3:
        ok = mc.is_moving() == 0 and (target is None or far(angles(), target) < 1.5)
        good = good + 1 if ok else 0
        time.sleep(0.1)
    return good == 3

def halt():
    """멈춤을 보내고, 정말 멈췄는지 읽는다"""
    try:
        mc.stop()
        if settled(seconds=3):
            return print('멈춤 명령을 보냈고 멈춘 것을 확인했어요.')
    except (Exception, SystemExit):
        pass
    print('멈췄는지 확인하지 못했어요. 모두 물러나세요. 담당자는 비상 정지 절차를 따르고 전원 차단 시 팔 바깥의 멀티탭 스위치를 끄세요. 팔이 떨어질 수 있어요.')

def grip(value):
    """그리퍼를 0(닫힘)~100(열림)으로 움직인다. 종류를 정하기 전에는 보내지 않는다."""
    kind = os.environ.get('GRIPPER')          # 1 적응형, 3 평행, 4 유연
    if kind not in ('1', '3', '4') or not 0 <= value <= 100:
        print('그리퍼 종류를 먼저 정하세요. 예) export GRIPPER=1   값은 0~100이에요.')
        return False
    if mc.is_moving() != 0 or mc.is_power_on() != 1:
        print('팔이 멈췄는지 또는 전원이 켜졌는지 확인할 수 없어요.')
        return False
    if not ask(f'집게를 {value}까지 움직여요. 손을 뺐나요?'):
        return False
    if mc.is_moving() != 0 or mc.is_power_on() != 1:
        return False
    if mc.set_gripper_value(value, 20, int(kind)) == -1:
        print('그리퍼가 대답하지 않아요. 종류와 케이블을 확인하세요.')
        return False
    time.sleep(2)
    return True

def problem(now, target, step=MAX_STEP):
    """보내면 안 되는 이유. 없으면 None"""
    if not valid(target):
        return '목표가 숫자 여섯 개가 아니에요.'
    if mc.is_power_on() != 1 or mc.is_all_servo_enable() != 1:
        return '로봇 전원이나 관절 모터가 준비되지 않았어요.'
    if mc.is_moving() != 0:
        return '로봇이 아직 움직이고 있어요.'
    calc, real = kin.pose(now)[:3], [round(v, 1) for v in coords()[:3]]
    if far(calc, real) > 10:
        return f'계산한 끝점 {calc}과 로봇이 말한 끝점 {real}이 10mm 넘게 달라요.'
    for i, (a, b) in enumerate(zip(now, target)):
        if not LOW[i] <= b <= HIGH[i]:
            return f'J{i+1} {b:.1f}도는 범위를 벗어나요.'
        if abs(b - a) > step + 0.01:
            return f'J{i+1}: {abs(b - a):.1f}도는 한 번에 너무 많아요. {step}도까지만 돼요.'
    z = kin.pose(target)[2]
    if z < FLOOR and z < calc[2]:
        return f'끝점이 {z:.0f}mm까지 내려가요. {FLOOR}mm가 한계예요.'

def move(target, speed=5, confirm=True):
    """확인하고, 한 번 보내고, 도착해서 멈췄는지 읽는다. 아니면 멈춤을 보낸다."""
    now = angles()
    why = problem(now, target)
    if why:
        print(why, '보내지 않았어요.')
        return False
    print('지금', [round(v, 1) + 0 for v in now])
    print('목표', [round(v, 1) + 0 for v in target])
    if (confirm or REAL) and not ask('둘레를 확인했나요?'):
        print('보내지 않았어요.')
        return False
    if mc.is_moving() != 0 or far(now, angles()) > 0.5:
        print('확인하는 사이에 자세가 바뀌었어요. 보내지 않았어요.')
        return False
    arrived = False
    try:
        if mc.send_angles([round(v, 2) for v in target], min(speed, MAX_SPEED)) == -1:
            print('이동 명령에 대답이 없어요.')
        else:
            arrived = settled(target)
    except KeyboardInterrupt:
        print('\nCtrl+C를 눌렀어요.')
    finally:
        if not arrived:
            halt()
    return arrived
