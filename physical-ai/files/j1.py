"""myCobot 280 RDK X5 · 한 축 관찰 실습. 기본 동작은 가상 실행."""
import argparse
import math
import sys
import time

LIMITS = [(-168, 168), (-135, 135), (-150, 150),
          (-145, 145), (-155, 160), (-180, 180)]


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def angles(arm):
    q = arm.get_angles()
    require(isinstance(q, list) and len(q) == 6, "각도 여섯 개를 받지 못했어요.")
    for i, (x, (lo, hi)) in enumerate(zip(q, LIMITS), 1):
        require(type(x) in (int, float) and math.isfinite(x)
                and lo <= x <= hi, f"J{i} 각도가 이상해요. 숫자가 아니거나 범위를 벗어났어요.")
    require(any(q[:3]), "J1~J3이 모두 0°로 나왔어요. 실제 자세와 비교해 보세요.")
    return q


def stationary(arm):
    require(arm.is_power_on() == 1, "로봇 전원이 켜졌는지 확인하지 못했어요.")
    require(arm.is_all_servo_enable() == 1, "관절 모터(서보)가 준비됐는지 확인하지 못했어요.")
    require(arm.is_moving() == 0, "로봇이 멈춰 있는지 확인하지 못했어요.")
    return angles(arm)


def run(arm, mode, ask=input):
    if mode == "read":
        print("관절각 [도]", angles(arm))
        print("전원", arm.is_power_on(), "서보", arm.is_all_servo_enable(),
              "이동 중", arm.is_moving())
        return
    first = stationary(arm)
    target = round(first[0] + 3.0, 2)
    print("시작 [도]", first, "→ J1 목표", target)
    require(all(lo + 5 <= x <= hi - 5 for x, (lo, hi) in zip(first, LIMITS))
            and target <= 163, "관절 각도가 범위 끝에 너무 가까워서 시작하지 않았어요.")
    if mode == "move":
        if sys.stdin.isatty():
            import termios
            termios.tcflush(sys.stdin, termios.TCIFLUSH)  # 미리 누른 키는 버린다
        require(ask("실물이 한 번 움직여요. 고정, 빈 경로, 정지 방법을 확인했으면 J1+3을 넣으세요: ")
                == "J1+3", "취소")
    now = stationary(arm)
    require(max(abs(x-y) for x, y in zip(first, now)) <= 0.15, "확인하는 사이에 자세가 바뀌었어요.")
    finished = False
    try:
        reply = arm.send_angle(1, target, 5)
        require(reply != -1, "이동 명령에 대답이 없어요. 로봇이 움직였는지 눈으로 확인하세요.")
        deadline = time.monotonic() + 5
        good = 0
        while time.monotonic() < deadline:
            time.sleep(0.15)
            q = angles(arm)
            require(first[0]-0.5 <= q[0] <= target+0.5, "J1이 예상한 범위를 벗어났어요.")
            require(max(abs(x-y) for x, y in zip(first[1:], q[1:])) <= 0.5,
                    "J1이 아닌 관절도 움직였어요.")
            if abs(q[0]-target) <= 0.5 and arm.is_moving() == 0:
                good += 1
                if good == 3:
                    print("끝 [도]", q, "· J1 오차", round(q[0]-target, 2))
                    finished = True
                    return
            else:
                good = 0
        raise RuntimeError("시간 안에 도착을 확인하지 못했어요.")
    finally:
        if not finished:
            print("멈춤 명령을 보내요. 실제로 멈췄는지 확인하세요. 처음 자세로 저절로 돌아가지 않아요.")
            arm.stop()


class Demo:
    def __init__(self):
        self.q = [0., -38., 85., -47., 0., 0.]

    def get_angles(self):
        return self.q.copy()

    def is_power_on(self):
        return 1

    def is_all_servo_enable(self):
        return 1

    def is_moving(self):
        return 0

    def send_angle(self, joint, target, speed):
        self.q[joint - 1] = target
        return 1

    def stop(self):
        print("연습용 멈춤")


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--read", action="store_true")
    flags.add_argument("--move", action="store_true")
    args = parser.parse_args()
    if not (args.read or args.move):
        print("연습용 · 실제 장치 연결 없음")
        run(Demo(), "demo")
        return
    if args.move:
        require(sys.stdin.isatty(), "실물은 터미널에서 직접 실행하세요.")
    from importlib.metadata import version
    require(version("pymycobot") == "4.0.8", "예제에 맞는 SDK 버전이 아니에요. pymycobot 4.0.8이 필요해요.")
    from pymycobot import MyCobot280RDKX5
    import fcntl
    arm = MyCobot280RDKX5("/dev/ttyS1", 1000000)
    port, send = arm._serial_port, arm._write
    fcntl.flock(port.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)  # 다른 실습 프로그램이 쓰는 중이면 멈춘다
    # 늦게 온 옛 대답을 버리고 보낸다. SDK는 버리지 않는다.
    arm._write = lambda c: (port.read(port.in_waiting), send(c))[1]
    time.sleep(0.5)
    try:
        run(arm, "read" if args.read else "move")
    finally:
        arm.close()


if __name__ == "__main__":
    try:
        main()
    except OSError as e:
        sys.exit(f"연결 실패 · 전원, 포트, 권한과 먼저 켜 둔 프로그램을 확인하세요. ({e})")
    except (RuntimeError, KeyboardInterrupt, EOFError) as e:
        sys.exit(f"실습 중단 · {e}")
