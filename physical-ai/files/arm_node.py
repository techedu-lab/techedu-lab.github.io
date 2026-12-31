# arm_node.py: 로봇의 지금 자세를 ROS 2로 알린다. 실물에서는 읽기만 하고 명령은 받지 않는다.
import math
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float32MultiArray
import arm

NAMES = ['joint2_to_joint1', 'joint3_to_joint2', 'joint4_to_joint3',
         'joint5_to_joint4', 'joint6_to_joint5', 'joint6output_to_joint6']
WHERE = '/real' if arm.REAL else '/fake'


class ArmNode(Node):
    def __init__(self):
        super().__init__('arm_node')
        self.pub = self.create_publisher(JointState, WHERE + '/joint_states', 10)
        self.create_timer(0.2, self.tell)
        if not arm.REAL:
            self.create_subscription(Float32MultiArray, WHERE + '/step', self.step, 1)

    def tell(self):
        msg = JointState(name=NAMES)
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.position = [math.radians(v) for v in arm.angles()]
        self.pub.publish(msg)

    def step(self, msg):
        if len(msg.data) != 2 or not all(math.isfinite(v) for v in msg.data):
            return print('[관절 번호, 각도]로 보내세요.')
        joint, degree = int(msg.data[0]), float(msg.data[1])
        if joint != msg.data[0] or not 1 <= joint <= 6:
            return print('관절 번호는 1~6이에요.')
        target = arm.angles()
        target[joint - 1] += degree
        why = arm.problem(arm.angles(), target)
        print(why or f'J{joint} {degree:+.0f}도')
        if not why:
            arm.mc.send_angles(target, 5)      # 움직이는 동안에도 tell()이 자세를 알린다


rclpy.init()
print('알리는 토픽:', WHERE + '/joint_states')
try:
    rclpy.spin(ArmNode())
except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
    print('\n끝냈어요.')
