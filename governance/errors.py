"""闸门异常：校验/净化/授权/限幅任一关拒绝即抛出。"""


class GateRejected(Exception):
    pass
