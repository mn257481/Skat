import json
import subprocess
import threading
import time
import cv2
from vosk import Model, KaldiRecognizer, SetLogLevel

SetLogLevel(-1)
plik = "video.MOV"

model = Model(lang="pl")
rec = KaldiRecognizer(model, 16000)

# Flaga -re wymusza odczyt audio w rzeczywistej prędkości filmu (1x)
proces = subprocess.Popen(
    ["ffmpeg", "-re", "-loglevel", "quiet", "-i", str(plik), "-ar", "16000", "-ac", "1", "-f", "s16le", "-"],
    stdout=subprocess.PIPE
)

# Transkrybcja głosu z filmu na tekst
def transkrybuj():
    while dane := proces.stdout.read(4000):
        if rec.AcceptWaveform(dane):
            if tekst := json.loads(rec.Result()).get("text"):
                print(f"\r\033[K{tekst}", flush=True)
        else:
            if czastkowy := json.loads(rec.PartialResult()).get("partial"):
                print(f"\r\033[K{czastkowy}...", end="", flush=True)

    if koniec := json.loads(rec.FinalResult()).get("text"):
        print(f"\r\033[K{koniec}", flush=True)

threading.Thread(target=transkrybuj, daemon=True).start()

# Wyświetlanie wideo w głównym wątku
cap = cv2.VideoCapture(str(plik))
cv2.namedWindow("Film", cv2.WINDOW_NORMAL)
start = time.perf_counter()

while cap.isOpened():
    ok, klatka = cap.read()
    if not ok:
        break
    cv2.imshow("Film", klatka)
    czas_filmu = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
    opoznienie = max(1, int((czas_filmu - (time.perf_counter() - start)) * 1000))
    if cv2.waitKey(opoznienie) & 0xFF == ord("q"):
        break

proces.terminate()
cap.release()
cv2.destroyAllWindows()
