#!/usr/bin/env python3
"""Drive a real NSH GTK process; use XTEST, not window-targeted XSendEvent."""
import os, re, subprocess as sp, sys, tempfile, time
from pathlib import Path

def x(*args):
    return sp.check_output(["xdotool", *map(str,args)], text=True,timeout=6).strip()
def key(k): x("key",k)
def down(k): x("keydown",k)
def up(k): x("keyup",k)
def waitfor(f, label):
    end=time.monotonic()+8
    while time.monotonic()<end:
        if v:=f(): return v
        if proc.poll() is not None: raise RuntimeError(f"fixture exited {proc.returncode}")
        time.sleep(.025)
    raise AssertionError("missing witness: "+label)
def lines(): return log.read_text(errors="replace").splitlines()
def mark(): return len(lines())
def seen(t,pattern):
    return waitfor(lambda: next((s for s in lines()[t:] if re.fullmatch(pattern,s)),None),pattern)
def wid(name):
    def lookup():
        p=sp.run(["xdotool","search","--onlyvisible","--name","^A3 "+name+"$"],capture_output=True,text=True)
        return p.stdout.strip().splitlines()[-1] if p.returncode==0 else None
    return waitfor(lookup,name)
def activate(w):
    x("windowactivate","--sync",w)
    waitfor(lambda:x("getactivewindow")==w,"active X11 window "+w)
def fence():
    t=mark();key("F12")
    return tuple(map(int,seen(t,r"A3 fence \d+ \d+").split()[-2:]))
def arm():
    t=mark();down("Return");seen(t,r"A3 down opt Enter Enter rep=false cap=true");seen(t,r"A3 armed Enter")
def release():
    t=mark();up("Return");seen(t,r"A3 up opt Enter Enter cap=(true|false)")
def assertcount(expected):
    value=fence()
    assert value==expected,(value,expected)
def plusopt(n): return (n[0]+1,n[1])
def focus(k):
    t=mark();key("F9" if k=="ord" else "F8");seen(t,"A3 focus "+k+" true")
def fresh(n):
    arm();assertcount(n);release();assertcount(plusopt(n));return plusopt(n)
def check(hook,binary):
    global proc,log
    log=Path(os.environ.get("A3_RESULTS","."))/f"a3-hook-{int(hook)}.log"
    with log.open("w") as out:
        proc=sp.Popen([binary],stdout=out,stderr=sp.STDOUT,env={**os.environ,"A3_WINDOW_HOOK":str(int(hook))})
    try:
        owner,peer=wid("Owner"),wid("Peer")
        activate(owner);key("Tab");key("F8")
        seen(0,r"A3 focus opt true");n=fence()
        assert n==(0,0),n
        # Keep synthetic autorepeat from rearming with a fresh key-down on focus return.
        sp.run(["xset","r","off"],check=True)
        n=fresh(n)
        t=mark();arm();activate(peer);seen(t,"A3 window owner false");seen(t,"A3 window peer true")
        t2=mark();activate(owner);seen(t2,"A3 window owner true");seen(t2,"A3 window peer false")
        release(); after=fence()
        print(f"window round trip hook={hook} before={n} after={after} lifecycle/blur={[s for s in lines()[t:] if 'lifecycle ' in s or 'focus opt' in s]}",flush=True)
        if hook: assert after==n,(after,n)
        assert after in [n,plusopt(n)],(after,n)
        n=fresh(after)
        if not hook: return
        # Suppress via Escape; require the real release is still delivered.
        arm();t=mark();key("Escape");seen(t,r"A3 down opt Escape Escape .*");release();assertcount(n);n=fresh(n)
        arm();focus("ord");focus("opt");release();assertcount(n);n=fresh(n)
        # Re-route focus to ordinary with Tab if disabling/removal leaves no target.
        for hot,w1,w2 in [("F6","enabled false","enabled true"),("F7","unmounted opt","mounted opt")]:
            arm();t=mark();key(hot);seen(t,"A3 "+w1)
            key("Tab");key("F9");t=mark();key(hot);seen(t,"A3 "+w2);key("F8")
            release();assertcount(n);n=fresh(n)
        down("Control_L");t=mark();down("Return");seen(t,r"A3 down opt Enter Enter rep=false cap=false")
        up("Control_L");release();assertcount(n)
        arm();t=mark();down("KP_Enter");up("KP_Enter");seen(t,r"A3 up opt Enter NumpadEnter cap=(true|false)")
        assertcount(n);release();n=plusopt(n);assertcount(n)
        # Positive repeat witness: wait for an actual server-generated repeat before release.
        sp.run(["xset","r","on"],check=True);sp.run(["xset","r","rate","350","10"],check=True)
        t=mark();arm();seen(t,r"A3 down opt Enter Enter rep=true cap=true");assertcount(n);release()
        n=plusopt(n);assertcount(n);sp.run(["xset","r","off"],check=True)
        focus("ord");down("Return");m=(n[0],n[1]+1);assertcount(m)
        up("Return");assertcount(m);focus("opt")
        # Mouse positioning is window-relative; click itself is untargeted XTEST.
        x("mousemove","--window",owner,"65","83");t=mark();x("click","1")
        seen(t,r"A3 action opt-press \d+");m=plusopt(m);assertcount(m)
        # Use upstream's public AT-SPI helper, targeting our PID and button.
        src=Path("crates/nsh-platform-linux/src/atspi_test.py").read_text()
        assert '"Activate"' in src and "os.getppid()" in src
        src=src.replace('"Activate"','"A3 Opt"').replace("os.getppid()",str(proc.pid))
        t=mark();sp.run([sys.executable,"-c",src],check=True,timeout=15);seen(t,r"A3 action opt-press \d+");assertcount(plusopt(m))
    finally:
        # Keep counter evidence and all events even on failure.
        print(log.read_text(errors="replace"),flush=True)
        proc.terminate()
        try: proc.wait(timeout=5)
        except sp.TimeoutExpired: proc.kill();proc.wait()
        for k in ["Control_L","KP_Enter","Return","Escape"]: up(k)

if __name__=="__main__":
    for enable in [True,False]: check(enable,sys.argv[1])
    print("PASS: A3 GTK qualification; inspect no-hook contrast in transcript")
