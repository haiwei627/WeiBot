class FaceReactions:
    """Debounce camera observations; emit one event per sustained episode."""
    def __init__(self, eye_seconds=2.0, threshold=.65):
        self.eye_seconds=eye_seconds; self.threshold=threshold
        self.seen=False; self.away=False
        self.absent_since=None; self.present_since=None
        self.closed_since=None; self.yawn_since=None
        self.eye_fired=False; self.yawn_fired=False
        self.last_yawn=float('-inf')

    def update(self, now, present, blink=0., jaw=0.):
        events=[]
        if not present:
            self.present_since=None
            self.closed_since=self.yawn_since=None
            self.eye_fired=self.yawn_fired=False
            if self.seen and not self.away:
                if self.absent_since is None: self.absent_since=now
                if now-self.absent_since >= 2.0:
                    self.away=True; events.append('away')
            return events
        self.absent_since=None
        if self.present_since is None: self.present_since=now
        if self.away:
            if now-self.present_since < .5: return events
            self.away=False; events.append('return')
        self.seen=True
        if blink >= self.threshold:
            if self.closed_since is None: self.closed_since=now
            if not self.eye_fired and now-self.closed_since > self.eye_seconds:
                self.eye_fired=True; events.append('drowsy')
        else:
            self.closed_since=None; self.eye_fired=False
        if jaw > .55 and not self.eye_fired:
            if self.yawn_since is None: self.yawn_since=now
            if not self.yawn_fired and now-self.yawn_since >= .7 and now-self.last_yawn >= 12:
                self.yawn_fired=True; self.last_yawn=now; events.append('yawn')
        elif jaw < .4 or self.eye_fired:
            self.yawn_since=None; self.yawn_fired=False
        return events
