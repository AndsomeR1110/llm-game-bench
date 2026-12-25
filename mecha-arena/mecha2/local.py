"""同进程快速对打，不走子进程，适合调参：

  from mecha2.local import play, duel
  play(MyBot1(), MyBot2(), seed=3)           # 一场三局两胜；对象要有 build(init)、act(状态)，可选 start(m)、rebuild(m)
  duel(配装a, 函数a, 配装b, 函数b, seed=3)     # 只打一局；函数收状态、返回指令，返回 Match 对象
不限时，也不检查指令写错没有（match.clean 会检查），正式比赛前请再用 mecha2.match 跑一遍。"""
from .bots import LocalBot
from .match import play_match
from .sim import Match


def play(a, b, seed=0, replay=None, names=("A", "B")):
    return play_match([LocalBot(a), LocalBot(b)], seed, names, replay)


def duel(build_a, act_a, build_b, act_b, seed=0, record=False):
    return Match([build_a, build_b], [act_a, act_b], seed=seed, record=record).run()
