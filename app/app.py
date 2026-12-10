import tkinter as tk
import cv2
from PIL import Image, ImageTk


W, H = 900, 600
cap = cv2.VideoCapture("video.mp4")
paused = False

root = tk.Tk()
canvas = tk.Canvas(root, width=W, height=H, bg="black", highlightthickness=0)
canvas.pack(side="left")

report = tk.Text(root, width=35, bg="#1e1e1e", fg="white", font=("Consolas", 10))
report.pack(side="right", fill="both", expand=True)

video_id = canvas.create_image(0, 0, anchor="nw")
btn = canvas.create_oval(W // 2 - 25, H - 70, W // 2 + 25, H - 20, fill="#333", outline="white", width=2)
btn_text = canvas.create_text(W // 2, H - 45, text="||", fill="white", font=("Arial", 14, "bold"))

def toggle(_=None):
    global paused
    paused = not paused
    canvas.itemconfig(btn_text, text="▶" if paused else "||")

for item in (btn, btn_text):
    canvas.tag_bind(item, "<Button-1>", toggle)

def update():
    if not paused:
        ret, frame = cap.read()
        if ret:
            frame = cv2.cvtColor(cv2.resize(frame, (W, H)), cv2.COLOR_BGR2RGB)
            canvas.photo = ImageTk.PhotoImage(Image.fromarray(frame))
            canvas.itemconfig(video_id, image=canvas.photo)
    root.after(33, update)

update()
root.mainloop()
cap.release()