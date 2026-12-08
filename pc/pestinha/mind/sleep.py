from ..log import log
from ..core.emotion import PRIORITY


class SleepController:
    def __init__(self, emotion, drives, memory, debug):
        self.emotion = emotion
        self.drives = drives
        self.memory = memory
        self.debug = debug
        self.asleep = False

    def can_sleep(self, body, in_flight, protest_stage, mission):
        emergency = self.drives.energy < 0.08
        return (self.drives.sleepy() and body.grounded and not body.held and not in_flight
                and (protest_stage < 2 or emergency) and not mission
                and self.emotion.current not in ("assustado", "dramatico"))

    def tick(self, now, body, in_flight, protest_stage, mission):
        if self.asleep:
            if self.drives.rested():
                self.wake(startled=False)
            else:
                self.emotion.force("dormindo", 0.3, now, PRIORITY["dormindo"], reason="Dormindo para recuperar energia")
        elif self.can_sleep(body, in_flight, protest_stage, mission):
            self.fall_asleep()

    def fall_asleep(self):
        self.asleep = True
        prefs = self.memory.consolidate()
        if self.debug():
            log(f"[sono] dormiu ({self.drives.describe()})")
            for ctx, action, mean, n in prefs:
                log(f"[sono]   {ctx} -> {action}: {mean:+.2f} ({n:.0f} episódios)")

    def wake(self, startled):
        self.asleep = False
        if startled:
            self.emotion.force("assustado", 1.2, priority=PRIORITY["assustado"], reason="Acordou no susto")
        if self.debug():
            how = "no susto" if startled else "descansado"
            log(f"[sono] acordou {how} ({self.drives.describe()})")
