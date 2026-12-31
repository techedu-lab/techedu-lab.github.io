# fake_arm.py: 진짜 로봇처럼 대답하는 연습용 가짜 로봇
import os, pty, select, signal, time, tty
import kin

LINK = os.path.expanduser('~/.mycobot_lab_sim')
master, slave = pty.openpty()
tty.setraw(slave)
if os.path.islink(LINK):
    os.unlink(LINK)
os.symlink(os.ttyname(slave), LINK)

START = [0.0, -5.0, -65.0, -20.0, 0.0, 0.0]        # 팔을 굽혀 끝이 아래를 보는 자세
now, goal, speed, grip = START, START, 5, 100
buf, last = b'', time.time()

def pack(values):
    return b''.join(int(round(v)).to_bytes(2, 'big', signed=True) for v in values)

def unpack(data):
    return [int.from_bytes(data[i:i+2], 'big', signed=True) for i in range(0, len(data), 2)]

def reply(cmd, data=b'\x01'):
    os.write(master, bytes([0xFE, 0xFE, len(data) + 2, cmd]) + data + b'\xFA')

print('가짜 로봇을 켰어요. 켜 둔 채로 다른 터미널을 쓰세요. 끌 때는 Ctrl+C')
for sign in (signal.SIGHUP, signal.SIGTERM):   # 터미널 창을 그냥 닫아도 포트를 치운다
    signal.signal(sign, signal.default_int_handler)
try:
    while True:
        ready, _, _ = select.select([master], [], [], 0.02)
        t = time.time()
        step, last = 1.8 * speed * (t - last), t      # 속도 100이면 1초에 180도
        now = [a + max(-step, min(step, b - a)) for a, b in zip(now, goal)]
        if ready:
            buf += os.read(master, 1024)
        while b'\xFE\xFE' in buf:
            buf = buf[buf.index(b'\xFE\xFE'):]
            if len(buf) < 3 or len(buf) < buf[2] + 3:
                break
            size, cmd = buf[2] + 3, buf[3]
            data, buf = buf[4:size - 1], buf[size:]
            if cmd == 0x20:                           # 각도 읽기
                reply(cmd, pack([v * 100 for v in now]))
            elif cmd == 0x23:                         # 좌표 읽기
                p = kin.pose(now)
                reply(cmd, pack([v * 10 for v in p[:3]] + [v * 100 for v in p[3:]]))
            elif cmd == 0x22:                         # 여섯 관절 이동
                goal, speed = [v / 100 for v in unpack(data[:12])], data[12]
                print('이동 명령', goal, '속도', speed)
                reply(cmd)
            elif cmd == 0x21:                         # 관절 하나 이동
                goal, speed = list(goal), data[3]
                goal[data[0] - 1] = unpack(data[1:3])[0] / 100
                print(f'J{data[0]} 이동 명령', goal[data[0] - 1], '속도', speed)
                reply(cmd)
            elif cmd == 0x29:                         # 멈춤
                goal = list(now)
                print('멈춤 명령')
                reply(cmd)
            elif cmd == 0x65:                         # 그리퍼 읽기
                reply(cmd, bytes([grip]))
            elif cmd == 0x67:                         # 그리퍼 이동
                grip = data[0]
                print('그리퍼', grip)
                reply(cmd)
            elif cmd in (0x07, 0x2B):                 # 오류 없음, 움직이는 중
                busy = max(abs(a - b) for a, b in zip(now, goal)) > 0.01
                reply(cmd, bytes([int(cmd == 0x2B and busy)]))
            else:
                reply(cmd)
except KeyboardInterrupt:
    if os.path.islink(LINK) and os.readlink(LINK) == os.ttyname(slave):   # 내가 만든 것만 치운다
        os.unlink(LINK)
    print('\n가짜 로봇을 껐어요.')
