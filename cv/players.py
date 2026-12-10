import time

import cv2
import numpy as np
import utils

# TODO Capture a frame when a card has been played and look at the difference then

already_played_cards_hulls = []

is_possible_card_waiting = 0
possible_card_waiting = ([], 0)

def test_card_detection(frame, ovarlays_frame):
    global is_possible_card_waiting, possible_card_waiting

    imgray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    blurred = cv2.blur(frame, (3, 3))

    # Only include white parts
    only_white_gray = cv2.inRange(blurred, np.array([100, 100, 100]), np.array([255, 255, 255]))

    # Remove the spots where the cards have already been played to ignore them
    for played_card_hull in already_played_cards_hulls:
        cv2.drawContours(only_white_gray, [played_card_hull], 0, 0, -1)

    only_white = cv2.cvtColor(only_white_gray, cv2.COLOR_GRAY2BGR)

    contours, hierarchy = cv2.findContours(only_white_gray, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    # print(f"Amount of countours: {len(contours)}")
    for idx in range(len(contours)):
        contour = contours[idx]

        # Ignore extremely small contours
        area = cv2.contourArea(contour)
        if area < 2000:
            continue

        # Is the convex hull matching a rectangle?
        hull = cv2.convexHull(contour)
        epsilon = 0.06 * cv2.arcLength(hull, True)
        approx_hull = cv2.approxPolyDP(hull, epsilon, True)
        num_sides = len(approx_hull)
        if num_sides != 4:
            continue

        (x, y), (w, h), angle = cv2.minAreaRect(contour)
        box_area = w * h
        rectangularity = area / box_area
        # if rectangularity < 0.7:
        #     continue

        # TODO Check ratio between sides
        aspect_ratio = max(w, h) / min(w, h)
        if not (1.75 < aspect_ratio < 1.85):
            continue
        print(aspect_ratio)

        cv2.drawContours(only_white, [approx_hull], 0, (255, 255, 0), -1)

        cX, cY = utils.get_contour_center(contour)
        text_size = cv2.getTextSize(str(num_sides), cv2.FONT_HERSHEY_SIMPLEX, 1, 2)[0]
        textX = text_size[0] // 2
        cv2.putText(only_white, str(num_sides), (cX - textX, cY + 42), cv2.FONT_HERSHEY_SIMPLEX,
                    1, (0, 0, 0), 2)

        # Check if it matches the card waiting, if it roughly does for some time, count it in
        # Gotta check if the contour matches possible_card_waiting
        if is_possible_card_waiting == 0:
            is_possible_card_waiting = 1
            possible_card_waiting = (contour, time.time())
        elif time.time() - possible_card_waiting[1] > 2:
            # TODO Add card
            already_played_cards_hulls.append(hull)
            # Reset
            is_possible_card_waiting = 0

    cv2.imshow("WAH", only_white)