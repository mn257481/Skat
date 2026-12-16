from collections import deque

import cv2
import numpy as np

# A small state machine that notices when a card is played in the middle of the table:
#
#   "Waiting"        -> compare every frame with the saved frame. When the middle differs enough,
#                        move on to "Verifying".
#   "Verifying"  -> wait for the middle to stop moving (a passing hand is not a card), then check
#                        whether what changed looks like a card.
#                        Card:     -> "Card was played" (and the current frame becomes the saved frame)
#                        No card:  -> "Waiting"
#   "Card was played" -> kept for a moment so it can be seen, then back to "Waiting"

STATE_WAITING = "Waiting"
STATE_VERIFYING = "Verifying"
STATE_CARD_PLAYED = "Card was played"

# The middle of the table as fractions of the frame: (left, top, right, bottom)
# TODO This is hard coded for testing purposes but preferably it shouldn't be necessary
# TODO Perhaps add another state like "Starting" and determine the bounding box from the first card played?
MIDDLE = (0.30, 0.44, 0.72, 0.64)

# A pixel counts as changed if any of its color channels changed by more than this (0-255)
PIXEL_DIFF_THRESHOLD = 40
# The middle has to have this fraction of changed pixels to start verifying
TRIGGER_RATIO = 0.04

# The middle counts as "not moving" if less than this fraction of it changed over the last STILL_LOOKBACK frames
STILL_LOOKBACK = 8
STILL_RATIO = 0.01

# Paper is bright and hardly saturated, unlike the orange table and skin
PAPER_MAX_SATURATION = 65
PAPER_MIN_VALUE = 90
# Area of a card (or a few cards touching) relative to the whole frame
CARD_MIN_AREA = 0.004
CARD_MAX_AREA = 0.04
# How well the shape has to fill its bounding rectangle (1 = a perfect rectangle)
CARD_MIN_RECTANGULARITY = 0.8

# How long "Card was played" stays visible
CARD_PLAYED_FRAMES = 15

state: str = STATE_WAITING
saved_frame = None
recent_middles = deque(maxlen=STILL_LOOKBACK + 1)
verifying_frames = 0
card_played_frames = 0
last_card_box = None


def set_state(new_state):
    global state
    if new_state != state:
        print(f"{state} -> {new_state}")
    state = new_state

def middle_rect(frame):
    height, width = frame.shape[:2]
    left, top, right, bottom = MIDDLE
    return int(left * width), int(top * height), int(right * width), int(bottom * height)

def blur(frame):
    return cv2.GaussianBlur(frame, (5, 5), 0)

def difference(blurred_a, blurred_b):
    """Per pixel, the biggest change in any colour channel."""
    return np.max(cv2.absdiff(blurred_a, blurred_b), axis=2)

def find_card(blurred_frame, diff):
    """Looks for a card among the pixels that are both new and paper-coloured.

    Returns the rotated rectangle of the card, or None."""
    hsv = cv2.cvtColor(blurred_frame, cv2.COLOR_BGR2HSV)
    paper = (hsv[:, :, 1] < PAPER_MAX_SATURATION) & (hsv[:, :, 2] > PAPER_MIN_VALUE)
    new_paper = (paper & (diff > PIXEL_DIFF_THRESHOLD)).astype(np.uint8) * 255

    # The printed pictures leave holes in the paper, close them
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    new_paper = cv2.morphologyEx(new_paper, cv2.MORPH_CLOSE, kernel)
    new_paper = cv2.morphologyEx(new_paper, cv2.MORPH_OPEN, kernel)

    frame_area = blurred_frame.shape[0] * blurred_frame.shape[1]
    contours, _ = cv2.findContours(new_paper, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for contour in contours:
        area = cv2.contourArea(contour)
        if not (CARD_MIN_AREA * frame_area <= area <= CARD_MAX_AREA * frame_area):
            continue

        rect = cv2.minAreaRect(contour)
        (_, _), (w, h), _ = rect
        if w * h == 0 or area / (w * h) < CARD_MIN_RECTANGULARITY:
            continue

        if best is None or area > best[0]:
            best = (area, rect)

    return None if best is None else best[1]


def test_card_detection(frame, ovarlays_frame):
    global saved_frame, verifying_frames, card_played_frames, last_card_box

    blurred = blur(frame)

    # Save the first frame
    if saved_frame is None:
        saved_frame = blurred
        recent_middles.clear()
        set_state(STATE_WAITING)

    left, top, right, bottom = middle_rect(frame)

    diff = difference(blurred, saved_frame)
    middle_diff = diff[top:bottom, left:right]
    changed_ratio = np.count_nonzero(middle_diff > PIXEL_DIFF_THRESHOLD) / middle_diff.size

    recent_middles.append(blurred[top:bottom, left:right])

    if state == STATE_WAITING or state == STATE_CARD_PLAYED:
        if state == STATE_CARD_PLAYED:
            card_played_frames -= 1
            if card_played_frames <= 0:
                set_state(STATE_WAITING)

        if changed_ratio > TRIGGER_RATIO:
            verifying_frames = 0
            set_state(STATE_VERIFYING)

    elif state == STATE_VERIFYING:
        verifying_frames += 1

        # Has the middle calmed down?
        moved = 1.0
        if len(recent_middles) == recent_middles.maxlen:
            movement = difference(recent_middles[-1], recent_middles[0])
            moved = np.count_nonzero(movement > PIXEL_DIFF_THRESHOLD) / movement.size

        if moved < STILL_RATIO:
            card = find_card(blurred, diff)
            if card is not None:
                # The new situation is the one to compare with from now on
                saved_frame = blurred
                last_card_box = cv2.boxPoints(card).astype(np.int32)
                card_played_frames = CARD_PLAYED_FRAMES
                set_state(STATE_CARD_PLAYED)
            else:
                saved_frame = blurred
                set_state(STATE_WAITING)

    # Show the difference between the saved frame and the current one
    shown = cv2.cvtColor(diff, cv2.COLOR_GRAY2BGR)
    cv2.rectangle(shown, (left, top), (right, bottom), (0, 255, 255), 2)
    cv2.putText(shown, f"{state} ({changed_ratio:.3f})", (left, top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                (0, 255, 255), 2)
    cv2.imshow("Difference", shown)

    cv2.putText(ovarlays_frame, state, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    if state == STATE_CARD_PLAYED and last_card_box is not None:
        cv2.polylines(ovarlays_frame, [last_card_box], True, (0, 255, 0), 3)