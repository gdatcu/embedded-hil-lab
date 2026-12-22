"""Analizorul logic pornit din Python prin sigrok-cli (subprocess).
Optiunile sunt cele din manualul sigrok-cli; le verifici la tine cu: sigrok-cli --help."""
import os, subprocess, time
from timpi import citeste_csv


from orchestrare import EroareBanc


class EroareCaptura(EroareBanc):
    """Problema a lantului de masura (analizor, USB, sigrok-cli), NU a dispozitivului testat."""


class Analizor:
    def __init__(self, exe="sigrok-cli", driver="fx2lafw", folder="capturi"):
        self.exe, self.driver, self.folder = exe, driver, folder
        os.makedirs(folder, exist_ok=True)

    def scan(self):
        r = subprocess.run([self.exe, "--scan"], capture_output=True, text=True, timeout=30)
        if self.driver not in r.stdout:
            raise EroareCaptura(f"analizorul nu apare la --scan:\n{r.stdout}{r.stderr}")
        return r.stdout

    def porneste(self, nume, rata, durata_s, canale, trigger=None):
        """Porneste captura in fundal si intoarce procesul. Fisierul .sr e dovada bruta."""
        cale = os.path.join(self.folder, nume + ".sr")
        cmd = [self.exe, "-d", self.driver, "-c", f"samplerate={int(rata)}",
               "--samples", str(int(rata * durata_s)), "-C", ",".join(canale), "-o", cale]
        if trigger:                                     # de exemplu "D0=r"; trigger software (7.1)
            cmd += ["-t", trigger]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        proc.cale, proc.t0 = cale, time.monotonic()
        return proc

    def asteapta(self, proc, timeout_s=60):
        try:
            _, err = proc.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            raise EroareCaptura("captura nu s-a terminat (trigger neindeplinit sau USB blocat)")
        if proc.returncode != 0 or not os.path.exists(proc.cale):
            raise EroareCaptura(f"sigrok-cli a esuat ({proc.returncode}): {err.strip()}")
        return proc.cale

    def citeste(self, cale_sr):
        """Converteste .sr -> CSV si il citeste (rata, nume, coloane)."""
        cale_csv = cale_sr[:-3] + ".csv"
        r = subprocess.run([self.exe, "-i", cale_sr, "-O", "csv", "-o", cale_csv],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise EroareCaptura(f"conversia CSV a esuat: {r.stderr.strip()}")
        return citeste_csv(cale_csv)

    def decodeaza(self, cale_sr, decodor, adnotari):
        """De exemplu decodor='uart:rx=D3:baudrate=115200', adnotari='uart=rx-data'."""
        r = subprocess.run([self.exe, "-i", cale_sr, "-P", decodor, "-A", adnotari],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise EroareCaptura(f"decodorul a esuat: {r.stderr.strip()}")
        return r.stdout.splitlines()
