"""Legatura seriala cu o placa: o linie trimisa, o linie primita, cu termen limita (4.5)."""
import time


class Placa:
    def __init__(self, port, baud=115200, timeout_s=2.0):
        import serial                              # pyserial
        self.port = port
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, baud, 0.05
        self.s.dtr = self.s.rts = False            # nu atingem EN si GPIO0 la deschidere (4.1)
        self.timeout_s = timeout_s
        self.s.open()

    def _linie(self, t_fin):
        buf = b""
        while time.monotonic() < t_fin:
            buf += self.s.read(1)
            if buf.endswith(b"\n"):
                return buf.decode(errors="replace").strip()
        raise TimeoutError(f"{self.port}: niciun raspuns complet (primit: {buf!r})")

    def cere(self, comanda):
        self.s.reset_input_buffer()
        self.s.write((comanda + "\n").encode())
        return self._linie(time.monotonic() + self.timeout_s)

    def asteapta(self, prefix, timeout_s=5.0):
        """Asteapta o linie nesolicitata (de exemplu READY dupa un reset)."""
        t_fin = time.monotonic() + timeout_s
        while True:
            linie = self._linie(t_fin)
            if linie.startswith(prefix):
                return linie

    def reset(self):
        self.s.reset_input_buffer()
        self.s.rts = True                          # RTS -> EN (4.1)
        time.sleep(0.1)
        self.s.rts = False
        return self.asteapta("READY")

    def inchide(self):
        self.s.close()
