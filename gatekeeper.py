"""
gatekeeper.py  –  GPU-rig game limiter
• Time window: 15:00–23:00   • Daily cap 4 h   • Weekly cap 10 h (reset Sunday)
• Targets: edit TARGETS list
Requires: psutil
"""
import datetime as dt, json, psutil, time
import logging, os

from pathlib import Path

# ── CONFIG ───────────────────────────────────────────────
TARGETS = ['rocketleague.exe']   # lowercase!
ALLOWED_START, ALLOWED_END = 9, 23                 # 9 a.m.-11 p.m.
DAILY_LIMIT_HRS, WEEKLY_LIMIT_HRS = 4.0, 20.0
DATA_FILE = Path(__file__).with_suffix(".json")
CHECK_INTERVAL_S = 15                              # 15 s
# ─────────────────────────────────────────────────────────
# ── RELIABLE LOG FILE ─────────────────────────────────────────────
LOG_PATH = Path(__file__).with_suffix('.log')  # e.g. C:\Limiter\gatekeeper.log
import logging, sys
logging.basicConfig(
        filename=str(LOG_PATH),
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
)
log = logging.getLogger("gatekeeper")


def load_counters():
    try:
        with DATA_FILE.open() as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"daily":0.0,"weekly":0.0,
                "last_date":dt.date.today().isoformat(),
                "last_week":dt.date.today().isocalendar().week}

def save_counters(c):  DATA_FILE.write_text(json.dumps(c))

def any_target_running():
    return any((p.info["name"] or "").lower() in TARGETS
               for p in psutil.process_iter(["name"]))

def kill_targets(reason):
    for p in psutil.process_iter(["pid","name"]):
        if (p.info["name"] or "").lower() in TARGETS:
            try:
                p.kill()
                print(f"⛔ {p.info['name']} – {reason}")
            except psutil.AccessDenied:
                pass

state = load_counters()
last_check = dt.datetime.now()

def monitor(startUp=False):
    global last_check, state
    now = dt.datetime.now()

    # daily / weekly resets
    if now.date().isoformat() != state["last_date"]:
        state["daily"] = 0.0;  state["last_date"] = now.date().isoformat()
    if now.isocalendar().week != state["last_week"]:
        state["weekly"] = 0.0; state["last_week"] = now.isocalendar().week

    delta_hrs = CHECK_INTERVAL_S/3600.0 #(now - last_check).total_seconds()
    last_check = now

    running = any_target_running() if not startUp else False
    within = ALLOWED_START <= now.hour <= ALLOWED_END

    if running and within:
        state["daily"]  += delta_hrs
        state["weekly"] += delta_hrs
        save_counters(state)
        print(f"Daily: {state["daily"]}\nWeekly: {state["weekly"]}")

    if running and (not within or
                    state["daily"]>=DAILY_LIMIT_HRS or
                    state["weekly"]>=WEEKLY_LIMIT_HRS):
        reason = ("window" if not within else
                  "daily-limit" if state["daily"]>=DAILY_LIMIT_HRS else
                  "weekly-limit")
        kill_targets(reason)

    log.info("running=%s within=%s  daily=%.2f  weekly=%.2f",
         running, within, state['daily'], state['weekly'])



if __name__ == "__main__":
    print("GameGatekeeper running")
    monitor(startUp=True)
    while True:
        time.sleep(CHECK_INTERVAL_S)
        try:
            monitor()
        except Exception as e:
            print("Error:",e)            # never exits – logs & retries
