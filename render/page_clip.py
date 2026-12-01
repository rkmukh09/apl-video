import sys; sys.path.insert(0,'/home/claude/apl-video/render')
import video as v, numpy as np
L,f,amb=v.build()
prev=L['10_cta_permits']['base']
def frames():
    for n in range(int(5.5*30)):
        t=n/30; yield v.compose(L,f,amb,'12_ai',t,prev,33.5+t,True,5.5)
v.encode('/home/claude/video/robot_test.mp4',frames())
