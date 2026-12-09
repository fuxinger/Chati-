def direct(x):
    v = x
    return v

def overwritten(x):
    v = x
    v = 0
    return v

def choice(x, flag):
    v = 0
    if flag:
        v = x
    return v

def constant(x):
    return 7
