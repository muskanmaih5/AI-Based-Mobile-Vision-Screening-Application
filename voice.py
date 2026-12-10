"""
voice.py - speaks short prompts with pyttsx3 (in a separate thread so the UI never freezes).
If pyttsx3 does not work, the app simply runs without voice.
"""
import queue
import threading


class Voice:
    def __init__(self, enabled=True, rate=165):
        self.enabled = enabled
        self.rate = rate
        self.q = queue.Queue()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", self.rate)
        except Exception:
            self.enabled = False
            return
        while True:
            text = self.q.get()
            if text is None:
                break
            try:
                engine.say(text)
                engine.runAndWait()
            except Exception:
                pass

    def say(self, text):
        if not self.enabled:
            return
        while not self.q.empty():          # drop the old prompt
            try:
                self.q.get_nowait()
            except queue.Empty:
                break
        self.q.put(text)

    def close(self):
        self.q.put(None)
